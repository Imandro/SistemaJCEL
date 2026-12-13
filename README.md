# Sistema Dashboard

Inventory, Sales & Repair Management System in Python using PySide6.

## Web dashboard (Bootstrap + FastAPI)

Interfaz web pensada sobre todo para **consulta** (solo lectura recomendada): resumen por sucursal, inventario, reparaciones y búsqueda de productos. Usa la misma base SQLite local que PySide6 (en Windows: `%USERPROFILE%\.sistemadashboard\local.db`).

1. `pip install -r requirements.txt` (incluye `itsdangerous` para cookies de sesión).
2. En `.env`: un `SECRET_KEY` fuerte. En desarrollo, `WEB_CORS_ORIGINS` puede quedarse en `http://127.0.0.1:8765` y `http://localhost:8765`; en producción conviene restringirlo al origen HTTPS del sitio que sirve el HTML. Puerto y host: `WEB_PORT` (8765), `WEB_HOST`.
3. Logo opcional: `app/assets/logo.png`.
4. Arranque desde la raíz del repo:

```bash
python -m app.web.main
```

También: `python run_web_dashboard.py`. Equivalente: `uvicorn app.web.main:app --host 0.0.0.0 --port 8765`.

5. Navegador: `http://127.0.0.1:8765` — mismo usuario y contraseña que en el escritorio.

Evitar muchas escrituras concurrentes en SQLite entre escritorio y web.

## Architecture
- **Offline-First**: Uses local SQLite embedded database as source of truth when offline.
- **Cloud Database (Neon)**: The central source of truth is a PostgreSQL database hosted on Neon.
- **Bi-directional Sync**: A sync engine (push/pull) updates local DB and Neon using last-write-wins logic.
- **Optional Gateway**: A FastAPI backend is provided for heavy workloads to prevent exhausting Neon connection limits.

## Primary setup configuration
Copy `config.example.env` to `.env`.

### Neon Database Connection
1. Set `NEON_DATABASE_URL` in `.env`: `NEON_DATABASE_URL=postgres://user:password@<neon-host>:5432/<db>?sslmode=require`
2. You can also configure the Neon URL securely inside the application UI via Keyring storage.

### Local Initialization & Migrations
The project uses `alembic` configured for dual environments.

1. **Local SQLite Initialization**: 
   `python scripts/manage.py migrate --target sqlite`
2. **Neon Production Database Migrations**:
   First, ensure your `NEON_DATABASE_URL` is set, then run:
   `python scripts/manage.py migrate --target neon`
   (Or use the provided `bash scripts/neon_setup.sh` utility).

## Packaging & Security
- Never hardcode your Neon credentials. Use environment variables for CI or keyring for Desktop users.
- Use GitHub Actions to build macOS/Windows/Linux binaries which embed PySide6 and Postgres bindings.
- Check `build.spec` for PyInstaller configuration.

## Used and refurbished phones

From **Inventory -> Phones**, register one physical record per phone: IMEI 1/2 or serial, battery health, condition, functional tests, carrier, activation lock, accessories, warranty, location, and unit price. After saving the record, download a compact sticker as **PNG** or **PDF (50 x 30 mm)**; both include the model name below the QR.

The same QR is resolved by the native sales screen, the web dashboard camera scanner, and a USB scanner that types into the scan field. The payload contains the technical fields needed for offline lookup plus a token for the complete record.

The application remains offline-first. After **12 hours** without a successful sync it shows an alert; after **48 hours** it blocks sales, new records, and inventory changes until internet is restored and **Sync now** succeeds.

