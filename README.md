# FolderVault

A Windows-only Python desktop app that locks any folder by compressing it into
an AES-256 encrypted 7-Zip archive, hides the archive in `C:\ProgramData\FolderVault`,
and tracks the metadata in a local SQLite database.

The unlock password is **derived from the system clock at the moment of locking**,
so the user must read and remember it before closing the dialog.

---

## Features

- Modern dark-themed Tkinter GUI
- One-click **Lock Folder / Unlock Folder / View Locked Folders**
- 7-Zip AES-256 encryption with header encryption (`-mhe=on`)
- Encrypted archives stored under `C:\ProgramData\FolderVault\` with
  hidden + system attributes
- SQLite metadata store: original path, vault path, created time, lock status
- Original folder is deleted after a successful lock
- SHA-256 password hash only — plain passwords are never stored
- Logging to `C:\ProgramData\FolderVault\foldervault.log`
- Duplicate-lock detection
- PyInstaller-friendly (single-file build)

---

## Password format

The unlock password is generated when you lock the folder:

```
password = MM + "25" + HH
```

| Component | Meaning                          |
|-----------|----------------------------------|
| `MM`      | Current minute (zero-padded)     |
| `25`      | Fixed literal                    |
| `HH`      | Current hour, 24-hour clock      |

**Example:** at `15:22` the password is `222515`.

The app displays the password once after a successful lock. **Write it down** —
it cannot be recovered later.

---

## Requirements

- Windows 10 or 11
- Python 3.11+
- [7-Zip](https://www.7-zip.org/) 22.00+ installed

No third-party Python packages are needed at runtime; everything is in the
standard library. `pyinstaller` is only needed if you want a packaged `.exe`.

---

## 7-Zip setup

1. Download 7-Zip from <https://www.7-zip.org/> and install it
   (defaults to `C:\Program Files\7-Zip\`).
2. FolderVault locates `7z.exe` automatically by checking, in order:
   - `7z` on the `PATH`
   - `C:\Program Files\7-Zip\7z.exe`
   - `C:\Program Files (x86)\7-Zip\7z.exe`
3. **Optional — add 7-Zip to PATH** (recommended for the packaged `.exe`):
   - Open *Settings → System → About → Advanced system settings → Environment Variables*.
   - Edit `Path` (User or System) and add `C:\Program Files\7-Zip\`.
   - Restart any open terminals.

Verify it works:

```powershell
7z --help
```

The command FolderVault runs internally is:

```
7z a <vault_file>.7z <folder> -p<PASSWORD> -mhe=on -mx=5 -y
```

`-mhe=on` enables 7-Zip's encrypted-headers mode, which hides the archive's
file list until the correct password is supplied.

---

## Running from source

```powershell
git clone <this-repo>
cd "folder lock"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt   # only needed for packaging
python main.py
```

The first launch creates `C:\ProgramData\FolderVault\` and `vault.db`.

---

## Building a fully self-contained `.exe`

The packaged build bundles 7-Zip's standalone console binary (`7za.exe`)
**inside** the executable, so end users do **not** need to install 7-Zip
on their machine.

### One-time setup (on your build machine)

You can use **either** a normal 7-Zip install **or** the standalone "7-Zip Extra"
package. Pick one:

**Option A — Full 7-Zip install** *(recommended if you already have the installer)*

1. Run the 7-Zip installer (e.g. `7z2601-x64.exe`).
2. Copy these two files from `C:\Program Files\7-Zip\` into the project's `bin\` folder:

   ```
   folder lock\
   ├── bin\
   │   ├── 7z.exe         <-- copy from C:\Program Files\7-Zip\
   │   └── 7z.dll         <-- copy from C:\Program Files\7-Zip\
   ├── main.py
   ├── FolderVault.spec
   └── ...
   ```

**Option B — 7-Zip Extra (standalone)**

1. Download **"7-Zip Extra"** from <https://www.7-zip.org/>.
2. Copy `7za.exe` from that archive into `bin\7za.exe`.

Then install PyInstaller:

```powershell
pip install pyinstaller
```

### Build

```powershell
pyinstaller FolderVault.spec
```

The resulting `dist\FolderVault.exe` is a single ~10 MB file that contains:

- the Python interpreter,
- the Tkinter GUI runtime,
- your application code,
- a bundled `7za.exe`.

Ship just that one `.exe` to end users. At runtime PyInstaller unpacks
`7za.exe` to a temporary directory and the app finds it via the
bundled-resource lookup in [`utils.py`](utils.py).

> Run the `.exe` as an Administrator the first time so it can create
> `C:\ProgramData\FolderVault\`. Subsequent runs do not require elevation
> as long as the folder remains writable.

### Falling back to system 7-Zip when running from source

If you launch `python main.py` without dropping `7za.exe` into `bin\`, the
app falls back to a system-installed 7-Zip (PATH, `C:\Program Files\7-Zip\`,
or `C:\Program Files (x86)\7-Zip\`). This is convenient during development;
the bundled binary is only required for the packaged build.

---

## How it works

```
┌─────────────────┐      pick folder       ┌──────────────────────┐
│   Tkinter UI    │ ─────────────────────▶ │       vault.py       │
│                 │                        │ lock_folder()        │
│                 │ ◀───── password ───── │ unlock_folder()      │
└─────────────────┘                        └─────────┬────────────┘
                                                     │
                       7z a ... -pPWD -mhe=on        ▼
                                ┌──────────────────────────────┐
                                │ C:\ProgramData\FolderVault\  │
                                │   <folder>_<ts>.7z (hidden)  │
                                │   vault.db (SQLite)          │
                                │   foldervault.log            │
                                └──────────────────────────────┘
```

### Files

| File          | Responsibility                                              |
|---------------|-------------------------------------------------------------|
| `main.py`     | Entry point, top-level error handling                       |
| `ui.py`       | Tkinter GUI, dark theme, dialogs, background workers        |
| `vault.py`    | Lock/unlock orchestration around 7-Zip                      |
| `database.py` | SQLite schema and CRUD for locked-folder records            |
| `utils.py`    | Password derivation, hashing, logging, 7-Zip discovery,     |
|               | hidden-attribute toggling, safe subprocess wrapper          |

### Database schema

```sql
CREATE TABLE locked_folders (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    original_path TEXT NOT NULL UNIQUE,
    vault_path    TEXT NOT NULL,
    password_hash TEXT NOT NULL,        -- SHA-256, never plain text
    created_at    TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'locked'
);
```

---

## Security notes

- **AES-256 only** — encryption is delegated to 7-Zip, which uses AES-256 in CBC
  mode with a PBKDF2-style key derivation (SHA-256, 2^19 iterations).
- **Header encryption** (`-mhe=on`) hides filenames inside the archive.
- **No plain passwords on disk** — only the SHA-256 hash is stored, and only to
  let the app reject wrong passwords before invoking 7-Zip.
- **Safe subprocess usage** — commands are built as argument lists (no shell
  interpolation), and the console window is suppressed via `CREATE_NO_WINDOW`.
- The time-based password is intentionally short. It is meant as a *speed bump*
  against casual access — for high-value secrets, use a longer, user-chosen
  password by adjusting `generate_password()` in `utils.py`.

---

## Troubleshooting

| Symptom                                | Fix                                                       |
|----------------------------------------|-----------------------------------------------------------|
| "7-Zip not found"                      | Install 7-Zip, or add `C:\Program Files\7-Zip\` to PATH.  |
| "Encryption failed"                    | Check `foldervault.log`; usually a permission issue.      |
| Original folder didn't disappear       | Close any program that has files in it open, then retry.  |
| Can't see hidden archive in Explorer   | Enable *View → Hidden items* in File Explorer (expected). |
| Forgot the password                    | There is no recovery path — by design.                    |

Logs live at `C:\ProgramData\FolderVault\foldervault.log`.
