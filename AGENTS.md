# AGENTS.md

## Project
PySide6 desktop + FastAPI web dashboard for inventory, sales, and repairs. Offline-first: SQLite local DB, optional bidirectional sync to Neon PostgreSQL.

## Setup
- Python 3.11 is required.
- Create venv and install deps:
  - `python -m venv venv`
  - `venv\Scripts\python.exe -m pip install -r requirements.txt`
- Copy `config.example.env` to `.env` and set `NEON_DATABASE_URL`, `SECRET_KEY`, etc.
- Neon URL can also be stored in OS keyring via the app settings.

## Run
- Desktop: `venv\Scripts\python.exe -m app.main`
- Web: `venv\Scripts\python.exe run_web_dashboard.py` or `uvicorn app.web.main:app --host 0.0.0.0 --port 8765`
- Migrations: `venv\Scripts\python.exe scripts\manage.py migrate --target sqlite|neon`

## Structure
- `app/main.py`: desktop entrypoint; initializes schema and starts sync scheduler.
- `app/ui/`: PySide6 views; `main_window.py` is the shell.
- `app/web/`: FastAPI read-only web dashboard.
- `app/sync/`: bidirectional sync engine and scheduler.
- `app/models/`: SQLAlchemy models.
- `app/core/`: config, DB engines, security/keyring.
- `app/services/`: domain helpers (inventory audit via `record_stock_movement`).
- `scripts/manage.py`: Alembic wrapper.

## Important quirks
- The app expects to run from the repository root; relative paths such as `app/assets/profiles` depend on CWD.
- `ensure_local_schema()` only adds a few missing SQLite columns; schema changes need Alembic migrations too.
- Inventory stock changes must be audited: use `app.services.inventory.record_stock_movement` so the kardex (`stock_movements`) stays complete. Direct edits in the product dialog are recorded as `ajuste`; sales as `salida`; cancellations as `entrada`.
- `stock_movements` is append-only and synced bidirectionally. Neon must be migrated to head (`scripts/manage.py migrate --target neon`) before deploying model changes.
- Low-stock alerts use each product's `min_stock` (fallback 5), not a global constant.
- Inventory CSV: export uses UTF-8 BOM + `;`; import accepts `;`, `,`, `|`, `\t`, auto-maps Spanish/English headers, and audits stock as `ajuste`/`entrada`. Service in `app/services/inventory_csv.py`, dialog in `app/ui/inventory_csv_dialog.py`.
- Passwords use salted PBKDF2-HMAC-SHA256 (`pbkdf2_sha256$iterations$salt$hash`). Legacy unsalted SHA-256 hashes are accepted once and migrated automatically on the next successful login (desktop and web). The advanced config key comes from `ADVANCED_PASSWORD` in `.env` (never hardcoded); if empty, the advanced section stays locked. After 5 failed logins the dialog waits 15 seconds before retrying.
- Login session: `app.setQuitOnLastWindowClosed(False)` is required because the login is a `QDialog`; only `LoginDialog.request_exit()` (X / "Salir") sets `_exit_requested` and closes the app. A wrong password must only show inline feedback (never `reject()`/`QMessageBox`/`processEvents()`). All login buttons need `setAutoDefault(False)`: otherwise Enter on the password field activates the close button and exits the app.
- The web dashboard is read-only.
- No automated tests beyond scripts in `tmp/`.
- `venv`, `build`, `dist`, logs, and local DB are generated artifacts; `.gitignore` is configured.

## Verification
- Compile check: `venv\Scripts\python.exe -m py_compile app backend scripts`
- Import check: `venv\Scripts\python.exe -c "import app.main; import app.web.main; print('OK')"`