"""
Web dashboard: FastAPI + session cookie auth + static Bootstrap UI.

Run from repo root:
  python -m app.web.main
or:
  uvicorn app.web.main:app --host 0.0.0.0 --port 8765
"""
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings
from app.core.database import init_local_db
from app.web.routers import auth as auth_router
from app.web.routers import data as data_router
from app.web.routers import writes as writes_router

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
WEB_DIR = ROOT_DIR / "web"
ASSETS_DIR = ROOT_DIR / "app" / "assets"


def create_app() -> FastAPI:
    # Inicializa DB local (crea tablas faltantes y parcha columnas legadas).
    try:
        init_local_db()
    except Exception:  # noqa: BLE001 - el arranque no debe caer por esto
        pass

    app = FastAPI(title="Sistema Dashboard Web", version="2.0")

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.SECRET_KEY,
        session_cookie="jcel_session",
        max_age=60 * 60 * 24 * 7,
        same_site="lax",
        https_only=False,
    )

    cors_origins = [
        o.strip() for o in settings.WEB_CORS_ORIGINS.split(",") if o.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router.router, prefix="/api/auth")
    app.include_router(data_router.router, prefix="/api")
    app.include_router(writes_router.router, prefix="/api")

    if ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app


app = create_app()


def main() -> None:
    uvicorn.run(
        "app.web.main:app",
        host=settings.WEB_HOST,
        port=settings.WEB_PORT,
        reload=False,
    )


if __name__ == "__main__":
    main()
