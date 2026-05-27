"""Tkinter dark-theme GUI for FolderVault."""
from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import database
import vault
from utils import setup_logging

logger = setup_logging()

# Palette
BG = "#1e1e2e"
BG_ALT = "#252537"
FG = "#e4e4f0"
FG_MUTED = "#9090a8"
ACCENT = "#7c3aed"
ACCENT_HOVER = "#9560f5"
DANGER = "#ef4444"
SUCCESS = "#22c55e"


class FolderVaultApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("FolderVault — Secure Folder Locker")
        self.geometry("760x520")
        self.configure(bg=BG)
        self.minsize(680, 480)

        database.init_db()
        self._build_style()
        self._build_layout()
        self._refresh_list()

    # --- styling ---------------------------------------------------------
    def _build_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Dark.TFrame", background=BG)
        style.configure("DarkAlt.TFrame", background=BG_ALT)
        style.configure("Dark.TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        style.configure(
            "Title.TLabel",
            background=BG,
            foreground=FG,
            font=("Segoe UI Semibold", 18),
        )
        style.configure(
            "Muted.TLabel",
            background=BG,
            foreground=FG_MUTED,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Status.TLabel",
            background=BG_ALT,
            foreground=FG,
            font=("Segoe UI", 9),
            padding=8,
        )

        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground="white",
            padding=(16, 10),
            borderwidth=0,
            font=("Segoe UI Semibold", 10),
        )
        style.map(
            "Accent.TButton",
            background=[("active", ACCENT_HOVER), ("disabled", "#4b3a78")],
            foreground=[("disabled", "#cccccc")],
        )

        style.configure(
            "Ghost.TButton",
            background=BG_ALT,
            foreground=FG,
            padding=(16, 10),
            borderwidth=0,
            font=("Segoe UI Semibold", 10),
        )
        style.map("Ghost.TButton", background=[("active", "#33334a")])

        style.configure(
            "Vault.Treeview",
            background=BG_ALT,
            fieldbackground=BG_ALT,
            foreground=FG,
            rowheight=26,
            borderwidth=0,
        )
        style.configure(
            "Vault.Treeview.Heading",
            background=BG,
            foreground=FG_MUTED,
            font=("Segoe UI Semibold", 9),
            borderwidth=0,
        )
        style.map("Vault.Treeview", background=[("selected", ACCENT)])

        style.configure("Dark.Horizontal.TProgressbar", background=ACCENT, troughcolor=BG_ALT)

    # --- layout ----------------------------------------------------------
    def _build_layout(self) -> None:
        outer = ttk.Frame(self, style="Dark.TFrame", padding=20)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="Dark.TFrame")
        header.pack(fill="x")
        ttk.Label(header, text="🔒 FolderVault", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Compress, encrypt, and hide your folders with AES-256.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # Buttons row
        btn_row = ttk.Frame(outer, style="Dark.TFrame")
        btn_row.pack(fill="x", pady=(20, 12))

        ttk.Button(
            btn_row, text="Lock Folder", style="Accent.TButton", command=self._on_lock_folder
        ).pack(side="left")
        ttk.Button(
            btn_row, text="Lock File", style="Accent.TButton", command=self._on_lock_file
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            btn_row, text="Unlock", style="Ghost.TButton", command=self._on_unlock
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            btn_row,
            text="Refresh List",
            style="Ghost.TButton",
            command=self._refresh_list,
        ).pack(side="right")

        # Locked items list
        ttk.Label(outer, text="Locked items", style="Dark.TLabel").pack(
            anchor="w", pady=(8, 4)
        )

        list_frame = ttk.Frame(outer, style="DarkAlt.TFrame")
        list_frame.pack(fill="both", expand=True)

        cols = ("id", "name", "original", "created")
        self.tree = ttk.Treeview(
            list_frame,
            columns=cols,
            show="headings",
            style="Vault.Treeview",
            selectmode="browse",
        )
        self.tree.heading("id", text="#")
        self.tree.heading("name", text="Name")
        self.tree.heading("original", text="Original path")
        self.tree.heading("created", text="Locked at")
        self.tree.column("id", width=44, anchor="center")
        self.tree.column("name", width=160, anchor="w")
        self.tree.column("original", width=320, anchor="w")
        self.tree.column("created", width=140, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True, padx=8, pady=8)

        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", pady=8)

        # Progress + status bar
        self.progress = ttk.Progressbar(
            outer, mode="indeterminate", style="Dark.Horizontal.TProgressbar"
        )
        self.progress.pack(fill="x", pady=(12, 6))

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(
            outer,
            textvariable=self.status_var,
            style="Status.TLabel",
            anchor="w",
        ).pack(fill="x")

    # --- helpers ---------------------------------------------------------
    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg)
        self.update_idletasks()

    def _busy(self, busy: bool) -> None:
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _refresh_list(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)
        for entry in vault.list_locked():
            original = entry["original_path"]
            folder_name = Path(original).name or original
            self.tree.insert(
                "",
                "end",
                values=(entry["id"], folder_name, original, entry["created_at"]),
            )
        self._set_status(f"{len(self.tree.get_children())} item(s) locked.")

    def _selected_entry_id(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return int(self.tree.item(sel[0], "values")[0])

    # --- actions ---------------------------------------------------------
    def _on_lock_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select folder to lock")
        if folder:
            self._start_lock(folder)

    def _on_lock_file(self) -> None:
        file = filedialog.askopenfilename(title="Select file to lock")
        if file:
            self._start_lock(file)

    def _start_lock(self, target: str) -> None:
        def worker() -> None:
            try:
                self._set_status(f"Locking {target} …")
                self._busy(True)
                vault.lock_path(target)
                self._busy(False)
                logger.info("Lock complete.")
                self.after(0, self._refresh_list)
                self._set_status("Locked successfully.")
            except vault.VaultError as exc:
                msg = str(exc)
                self._busy(False)
                self._set_status("Lock failed.")
                self.after(0, lambda m=msg: messagebox.showerror("Lock failed", m))
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)
                self._busy(False)
                logger.exception("Unexpected lock error")
                self._set_status("Lock failed.")
                self.after(
                    0,
                    lambda m=msg: messagebox.showerror("Unexpected error", m),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_unlock(self) -> None:
        entry_id = self._selected_entry_id()
        if entry_id is None:
            messagebox.showinfo(
                "Select an item", "Pick a locked item from the list first."
            )
            return

        pwd = self._prompt_password()
        if pwd is None:
            return

        def worker() -> None:
            try:
                self._set_status("Unlocking …")
                self._busy(True)
                restored = vault.unlock_folder(entry_id, pwd)
                self._busy(False)
                self.after(
                    0,
                    lambda: messagebox.showinfo(
                        "Unlocked", f"Restored to:\n{restored}"
                    ),
                )
                self.after(0, self._refresh_list)
                self._set_status("Unlocked.")
            except vault.VaultError as exc:
                msg = str(exc)
                self._busy(False)
                self._set_status("Unlock failed.")
                self.after(0, lambda m=msg: messagebox.showerror("Unlock failed", m))
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)
                self._busy(False)
                logger.exception("Unexpected unlock error")
                self._set_status("Unlock failed.")
                self.after(
                    0,
                    lambda m=msg: messagebox.showerror("Unexpected error", m),
                )

        threading.Thread(target=worker, daemon=True).start()

    # --- dialogs ---------------------------------------------------------
    def _prompt_password(self) -> str | None:
        win = tk.Toplevel(self)
        win.title("Enter code")
        win.configure(bg=BG)
        win.geometry("360x180")
        win.transient(self)
        win.grab_set()

        ttk.Label(win, text="Enter unlock code", style="Title.TLabel").pack(
            pady=(18, 10)
        )

        result: dict[str, str | None] = {"value": None}

        entry = tk.Entry(
            win,
            show="•",
            font=("Consolas", 16),
            bg=BG_ALT,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            justify="center",
        )
        entry.pack(fill="x", padx=40)
        entry.focus_set()

        def submit(_evt: object = None) -> None:
            result["value"] = entry.get()
            win.destroy()

        entry.bind("<Return>", submit)

        btns = ttk.Frame(win, style="Dark.TFrame")
        btns.pack(pady=14)
        ttk.Button(btns, text="Unlock", style="Accent.TButton", command=submit).pack(
            side="left", padx=4
        )
        ttk.Button(
            btns, text="Cancel", style="Ghost.TButton", command=win.destroy
        ).pack(side="left", padx=4)

        self.wait_window(win)
        return result["value"]


def run() -> None:
    app = FolderVaultApp()
    app.mainloop()
