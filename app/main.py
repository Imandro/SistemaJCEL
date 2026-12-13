import sys
import os
import threading
from pathlib import Path
from datetime import datetime

# If frozen, change CWD to the executable directory IMMEDIATELY
# to avoid PermissionError in system32 during module imports
if getattr(sys, 'frozen', False):
    os.chdir(os.path.dirname(sys.executable))

# Add the project root to PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.core.security import load_neon_url
from app.ui.main_window import main as run_ui
from app.core.database import init_local_db
from app.sync.scheduler import start_scheduler, perform_sync


def _log_sync(message):
    try:
        with open("sync_log.txt", "a", encoding="utf-8") as log:
            log.write(message)
    except Exception:
        pass


def _initial_sync_worker():
    """Ejecuta la sincronización inicial sin bloquear la interfaz."""
    _log_sync(f"\n--- Sync Start: {datetime.now()} ---\n")
    try:
        perform_sync()
        _log_sync("Sync successful.\n")
    except Exception as e:
        _log_sync(f"Sync failed: {e}\n")
        print(f"Initial sync skipped (no internet?): {e}")


def initialize_app():
    # Load Neon URL from Keyring if available
    try:
        load_neon_url()
    except Exception as e:
        print(f"Neon URL could not be loaded from keyring: {e}")

    # Ensure local SQLite DB exists and schema is initialized
    init_local_db()

    # Start background sync scheduler
    try:
        start_scheduler()
    except Exception as e:
        print(f"Scheduler could not start: {e}")

    # Run the initial sync in the background so the UI appears immediately,
    # even if Neon is slow or unavailable.
    threading.Thread(target=_initial_sync_worker, name="initial-sync", daemon=True).start()


if __name__ == "__main__":
    initialize_app()
    import traceback
    try:
        run_ui()
    except Exception as e:
        with open("crash_log.txt", "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        print(f"CRASH DETECTED: {e}")
        # Re-raise to let the user see it in terminal if running manually
        raise
