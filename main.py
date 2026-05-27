"""FolderVault entry point."""
from __future__ import annotations

import sys
import traceback
from tkinter import messagebox

from utils import setup_logging


def main() -> int:
    logger = setup_logging()
    logger.info("FolderVault starting")
    try:
        import ui  # imported here so logging is configured first
        ui.run()
        return 0
    except Exception:  # noqa: BLE001
        logger.exception("Fatal error")
        try:
            messagebox.showerror("FolderVault", traceback.format_exc())
        except Exception:  # noqa: BLE001
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
