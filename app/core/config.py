from pydantic_settings import BaseSettings, SettingsConfigDict
import os
from pathlib import Path

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    APP_NAME: str = "Sistema Dashboard"
    APP_ENV: str = "development"
    SECRET_KEY: str = "your-super-secret-key-here"
    
    # Neon DB
    NEON_DATABASE_URL: str = ""
    
    # Store ID (for multi-store support)
    STORE_ID: str = "JCEL" # Possible values: "JCEL", "JCEL 2", "JCEL 3"
    
    # Sync Service URL (optional)
    SYNC_SERVICE_URL: str = "http://localhost:8000"

    # Web dashboard (FastAPI static UI)
    WEB_HOST: str = "0.0.0.0"
    WEB_PORT: int = 8765
    # Comma-separated origins for browser fetch + session cookies
    WEB_CORS_ORIGINS: str = "http://127.0.0.1:8765,http://localhost:8765"

    # Clave de la configuración avanzada (servidor/Neon). Se define en .env,
    # nunca en el código. Si está vacía, la sección avanzada queda bloqueada.
    ADVANCED_PASSWORD: str = ""
    
    # Local SQLite
    # Portable mode: set LOCAL_DB_PATH to a full (or relative) .db file path.
    # Example: LOCAL_DB_PATH=./data/local.db  (keeps DB next to the app)
    LOCAL_DB_PATH: str = ""
    LOCAL_DB_DIR: str = os.path.join(Path.home(), ".sistemadashboard")

    @property
    def local_db_file(self) -> str:
        """Resolved filesystem path to the local SQLite database."""
        if self.LOCAL_DB_PATH.strip():
            path = Path(self.LOCAL_DB_PATH).expanduser()
            if not path.is_absolute():
                # Relative paths are resolved from the current working directory,
                # which lets the app run in portable mode (e.g. ./data/local.db).
                path = (Path.cwd() / path).resolve()
            return str(path)
        return os.path.abspath(os.path.join(self.LOCAL_DB_DIR, "local.db"))

    @property
    def local_database_url(self) -> str:
        db_path = Path(self.local_db_file)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        # SQLAlchemy en Windows requiere formato 'sqlite:///C:/ruta/a/archivo.db'
        normalized = str(db_path).replace("\\", "/")
        return f"sqlite:///{normalized}"

settings = Settings()
