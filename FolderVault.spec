# -*- mode: python ; coding: utf-8 -*-
#
# Build the single-file Windows executable with:
#   pyinstaller FolderVault.spec
#
# Requirements before building:
#   - Install 7-Zip (https://www.7-zip.org/), then copy these two files into
#     the bin\ folder next to this spec file:
#       C:\Program Files\7-Zip\7z.exe   ->  bin\7z.exe
#       C:\Program Files\7-Zip\7z.dll   ->  bin\7z.dll
#
#   (Alternatively, drop a single 7za.exe from "7-Zip Extra" into bin\.)

import os

from PyInstaller.utils.hooks import collect_submodules

# Bundle whichever 7-Zip files are present in bin\.
_seven_zip_binaries = []
for _name in ("7z.exe", "7z.dll", "7za.exe"):
    _src = os.path.join("bin", _name)
    if os.path.isfile(_src):
        _seven_zip_binaries.append((_src, "bin"))

if not _seven_zip_binaries:
    raise SystemExit(
        "No 7-Zip binaries found in bin\\. Copy 7z.exe + 7z.dll "
        "(or 7za.exe) into the bin\\ folder before building."
    )

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=_seven_zip_binaries,
    datas=[],
    hiddenimports=collect_submodules('tkinter'),
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='FolderVault',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
