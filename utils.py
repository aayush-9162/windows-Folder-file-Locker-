"""Utility helpers."""
from __future__ import annotations

import ctypes
import logging
import os
import secrets
import shutil
import subprocess
import sys
from ctypes import wintypes
from datetime import datetime, timedelta
from pathlib import Path

VAULT_DIR = Path(r"C:\ProgramData\FolderVault")
LOG_FILE = VAULT_DIR / "foldervault.log"


def resource_path(relative: str) -> Path:
    """Return absolute path to a bundled resource.

    Works both when running from source and from a PyInstaller --onefile build,
    which extracts data to sys._MEIPASS at runtime.
    """
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return Path(base) / relative

FILE_ATTRIBUTE_HIDDEN = 0x02
FILE_ATTRIBUTE_SYSTEM = 0x04
FILE_ATTRIBUTE_NORMAL = 0x80


def ensure_vault_dir() -> Path:
    VAULT_DIR.mkdir(parents=True, exist_ok=True)
    return VAULT_DIR


def setup_logging() -> logging.Logger:
    ensure_vault_dir()
    logger = logging.getLogger("FolderVault")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    return logger


def generate_password(now: datetime | None = None) -> str:
    now = now or datetime.now()
    return f"{now.minute:02d}25{now.hour:02d}"


def is_valid_time_password(password: str, *, window_minutes: int = 1) -> bool:
    if not password or not password.isdigit() or len(password) != 6:
        return False
    now = datetime.now()
    for delta in range(-window_minutes, window_minutes + 1):
        if password == generate_password(now + timedelta(minutes=delta)):
            return True
    return False


def generate_master_key() -> str:
    """Random 256-bit key (hex) used as the actual 7-Zip password per vault."""
    return secrets.token_hex(32)


# --- Windows DPAPI wrapping --------------------------------------------------
# Used to encrypt the per-vault master key on disk so only the same Windows
# user account on this machine can decrypt it.

class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.c_void_p)]


_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_crypt32.CryptProtectData.argtypes = [
    ctypes.POINTER(_DATA_BLOB),
    wintypes.LPCWSTR,
    ctypes.POINTER(_DATA_BLOB),
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(_DATA_BLOB),
]
_crypt32.CryptProtectData.restype = wintypes.BOOL

_crypt32.CryptUnprotectData.argtypes = [
    ctypes.POINTER(_DATA_BLOB),
    ctypes.POINTER(wintypes.LPWSTR),
    ctypes.POINTER(_DATA_BLOB),
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(_DATA_BLOB),
]
_crypt32.CryptUnprotectData.restype = wintypes.BOOL

_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p

_CRYPTPROTECT_UI_FORBIDDEN = 0x01


def _make_in_blob(data: bytes) -> tuple[_DATA_BLOB, ctypes.Array]:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.c_void_p).value), buf


def dpapi_protect(data: bytes) -> bytes:
    in_blob, _keep = _make_in_blob(data)
    out_blob = _DATA_BLOB()
    if not _crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "FolderVault",
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    ):
        raise OSError(f"CryptProtectData failed (code {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        _kernel32.LocalFree(out_blob.pbData)


def dpapi_unprotect(data: bytes) -> bytes:
    in_blob, _keep = _make_in_blob(data)
    out_blob = _DATA_BLOB()
    if not _crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    ):
        raise OSError(f"CryptUnprotectData failed (code {ctypes.get_last_error()})")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        _kernel32.LocalFree(out_blob.pbData)


def find_7zip() -> str | None:
    """Locate a 7-Zip CLI binary.

    Search order:
      1. Bundled binary shipped with the app (7z.exe + 7z.dll, or 7za.exe).
         Works inside a PyInstaller --onefile build.
      2. 7z on PATH.
      3. Standard 7-Zip install locations.
    """
    for name in ("7z.exe", "7za.exe"):
        bundled = resource_path(f"bin/{name}")
        if bundled.is_file():
            return str(bundled)

    candidate = shutil.which("7z")
    if candidate:
        return candidate
    for path in (
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
    ):
        if Path(path).is_file():
            return path
    return None


def set_hidden(path: Path, hidden: bool = True) -> None:
    """Toggle hidden+system attributes on a file (Windows)."""
    if not path.exists():
        return
    attrs = FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM if hidden else FILE_ATTRIBUTE_NORMAL
    ctypes.windll.kernel32.SetFileAttributesW(str(path), attrs)


def run_hidden(cmd: list[str], timeout: int = 3600) -> subprocess.CompletedProcess:
    """Run a subprocess without flashing a console window."""
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    creationflags = 0x08000000  # CREATE_NO_WINDOW
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        startupinfo=startupinfo,
        creationflags=creationflags,
        timeout=timeout,
        check=False,
    )


def safe_archive_name(folder: Path) -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{folder.name}_{stamp}.7z"


def rmtree_safe(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
