"""Core lock/unlock orchestration around 7-Zip AES-256."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import database
from utils import (
    dpapi_protect,
    dpapi_unprotect,
    ensure_vault_dir,
    find_7zip,
    generate_master_key,
    is_valid_time_password,
    rmtree_safe,
    run_hidden,
    safe_archive_name,
    set_hidden,
    setup_logging,
)

logger = setup_logging()


class VaultError(Exception):
    """Raised for vault-level failures (missing 7-Zip, bad password, etc.)."""


@dataclass
class LockResult:
    vault_path: Path
    entry_id: int


def _require_7zip() -> str:
    exe = find_7zip()
    if not exe:
        raise VaultError(
            "7-Zip not found. Install 7-Zip and ensure 7z.exe is on PATH "
            r"or at C:\Program Files\7-Zip\7z.exe."
        )
    return exe


def lock_path(target: str | Path) -> LockResult:
    """Lock a folder OR a single file."""
    target = Path(target).resolve()
    if not target.exists():
        raise VaultError(f"Not found: {target}")
    if not (target.is_dir() or target.is_file()):
        raise VaultError(f"Unsupported path type: {target}")
    if database.is_locked(str(target)):
        raise VaultError("This item is already locked.")

    seven_zip = _require_7zip()
    vault_dir = ensure_vault_dir()
    archive_path = vault_dir / safe_archive_name(target)

    master_key = generate_master_key()

    logger.info("Locking: %s", target)

    # 7z a archive.7z <target> -pPASSWORD -mhe=on
    cmd = [
        seven_zip,
        "a",
        str(archive_path),
        str(target),
        f"-p{master_key}",
        "-mhe=on",
        "-mx=5",
        "-y",
    ]
    proc = run_hidden(cmd)
    if proc.returncode != 0 or not archive_path.exists():
        logger.error("7-Zip lock failed: %s", proc.stderr.strip() or proc.stdout.strip())
        archive_path.unlink(missing_ok=True)
        raise VaultError("Encryption failed. See log for details.")

    set_hidden(archive_path, hidden=True)

    encrypted_key = dpapi_protect(master_key.encode("utf-8"))

    entry_id = database.add_entry(
        original_path=str(target),
        vault_path=str(archive_path),
        encrypted_key=encrypted_key,
    )

    try:
        if target.is_dir():
            rmtree_safe(target)
        else:
            target.unlink(missing_ok=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not delete original %s: %s", target, exc)

    logger.info("Locked: %s -> %s", target, archive_path)
    return LockResult(vault_path=archive_path, entry_id=entry_id)


# Backwards-compatible alias.
lock_folder = lock_path


def unlock_folder(entry_id: int, password: str) -> Path:
    row = database.get_by_id(entry_id)
    if row is None:
        raise VaultError("Vault entry not found.")
    if row["status"] != "locked":
        raise VaultError("Folder is not in locked state.")

    if not is_valid_time_password(password):
        logger.warning("Bad time-code at unlock for entry %s", entry_id)
        raise VaultError("Incorrect code.")

    try:
        master_key = dpapi_unprotect(bytes(row["encrypted_key"])).decode("utf-8")
    except OSError as exc:
        logger.exception("DPAPI unwrap failed")
        raise VaultError(
            "Could not recover the encryption key. The vault may have been "
            "moved from another Windows account or machine."
        ) from exc

    seven_zip = _require_7zip()
    archive_path = Path(row["vault_path"])
    original_path = Path(row["original_path"])

    if not archive_path.exists():
        raise VaultError(f"Vault file missing: {archive_path}")

    set_hidden(archive_path, hidden=False)
    extract_to = original_path.parent
    extract_to.mkdir(parents=True, exist_ok=True)

    logger.info("Unlocking entry %s -> %s", entry_id, original_path)

    # 7z x archive.7z -oOUT -pMASTERKEY -y
    cmd = [
        seven_zip,
        "x",
        str(archive_path),
        f"-o{extract_to}",
        f"-p{master_key}",
        "-y",
    ]
    proc = run_hidden(cmd)
    if proc.returncode != 0:
        logger.error("7-Zip extract failed: %s", proc.stderr.strip() or proc.stdout.strip())
        set_hidden(archive_path, hidden=True)
        raise VaultError("Decryption failed.")

    archive_path.unlink(missing_ok=True)
    database.remove_entry(entry_id)
    logger.info("Folder unlocked: %s", original_path)
    return original_path


def list_locked():
    return database.list_locked()
