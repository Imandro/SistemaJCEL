import hashlib
import hmac
import os
import secrets

import keyring

from .config import settings

SERVICE_NAME = "SistemaDashboard"
KEY_DB_URL = "NEON_DATABASE_URL"

# Hash de contraseñas: PBKDF2-HMAC-SHA256 con salt aleatorio por usuario.
# Las contraseñas antiguas (SHA-256 sin salt) se aceptan una vez y se
# reemplazan automáticamente al iniciar sesión.
PBKDF2_ALGORITHM = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 600_000


def save_neon_url(url: str):
    keyring.set_password(SERVICE_NAME, KEY_DB_URL, url)
    settings.NEON_DATABASE_URL = url
    os.environ['NEON_DATABASE_URL'] = url
    # Refresh SQLAlchemy engine immediately
    from .database import refresh_neon_connection
    refresh_neon_connection()

def load_neon_url() -> str:
    url = keyring.get_password(SERVICE_NAME, KEY_DB_URL)
    if url:
        settings.NEON_DATABASE_URL = url
        os.environ['NEON_DATABASE_URL'] = url
        # Refresh SQLAlchemy engine so NeonSessionLocal is available
        from .database import refresh_neon_connection
        refresh_neon_connection()
    return url or ""

def clear_neon_url():
    try:
        keyring.delete_password(SERVICE_NAME, KEY_DB_URL)
    except keyring.errors.PasswordDeleteError:
        pass
    # Limpiar siempre settings/env, aunque el keyring no pueda borrar.
    settings.NEON_DATABASE_URL = ""
    os.environ.pop("NEON_DATABASE_URL", None)


def _legacy_sha256(password: str) -> str:
    return hashlib.sha256((password or "").encode("utf-8")).hexdigest()


def get_password_hash(password: str) -> str:
    """Devuelve un hash PBKDF2 con salt aleatorio, listo para guardar."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        (password or "").encode("utf-8"),
        bytes.fromhex(salt),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica el hash nuevo o el SHA-256 legado (sin salt).

    La comparación es de tiempo constante para no filtrar información.
    """
    stored = (hashed_password or "").strip()
    if not stored:
        return False

    if stored.startswith(f"{PBKDF2_ALGORITHM}$"):
        try:
            _, iterations, salt, digest = stored.split("$", 3)
            calculated = hashlib.pbkdf2_hmac(
                "sha256",
                (plain_password or "").encode("utf-8"),
                bytes.fromhex(salt),
                int(iterations),
            ).hex()
        except (TypeError, ValueError):
            return False
        return hmac.compare_digest(calculated, digest)

    # Compatibilidad con contraseñas creadas antes de este cambio.
    return hmac.compare_digest(_legacy_sha256(plain_password), stored.lower())


def password_needs_rehash(hashed_password: str) -> bool:
    """True si el hash es legado o usa menos iteraciones que las actuales."""
    stored = (hashed_password or "").strip()
    if not stored.startswith(f"{PBKDF2_ALGORITHM}$"):
        return True
    try:
        iterations = int(stored.split("$", 3)[1])
    except (IndexError, ValueError):
        return True
    return iterations < PBKDF2_ITERATIONS


def advanced_password_configured() -> bool:
    """La clave avanzada se configura por entorno, nunca en el código."""
    return bool((settings.ADVANCED_PASSWORD or "").strip())


def verify_advanced_password(candidate: str) -> bool:
    expected = (settings.ADVANCED_PASSWORD or "").strip()
    if not expected:
        return False
    return hmac.compare_digest((candidate or "").strip(), expected)
