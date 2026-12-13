from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings


def ensure_local_schema(engine):
    """Add columns missing on existing SQLite DBs (create_all does not alter)."""
    if engine.dialect.name != "sqlite":
        return
    inspector = inspect(engine)

    def _ensure_columns(table, columns):
        if not inspector.has_table(table):
            return
        existing = {c["name"] for c in inspector.get_columns(table)}
        missing = [(name, ddl) for name, ddl in columns if name not in existing]
        if not missing:
            return
        with engine.begin() as conn:
            for name, ddl in missing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {ddl}"))

    # Orders
    _ensure_columns("orders", [
        ("seller_name", "seller_name VARCHAR"),
        ("is_deleted", "is_deleted BOOLEAN DEFAULT 0"),
    ])

    # Products
    _ensure_columns("products", [
        ("currency", "currency VARCHAR DEFAULT 'NIO'"),
        ("brand", "brand VARCHAR"),
        ("supplier", "supplier VARCHAR"),
        ("location", "location VARCHAR"),
        ("notes", "notes TEXT"),
        ("min_stock", "min_stock INTEGER DEFAULT 5 NOT NULL"),
        ("is_active", "is_active BOOLEAN DEFAULT 1 NOT NULL"),
    ])

    # Order items (device-unit link)
    _ensure_columns("order_items", [
        ("device_unit_id", "device_unit_id VARCHAR"),
    ])

    # Portabilities (new module) - add missing cols on legacy DBs.
    _ensure_columns("portabilities", [
        ("is_deleted", "is_deleted BOOLEAN DEFAULT 0"),
        ("completed_at", "completed_at DATETIME"),
        ("folio", "folio VARCHAR"),
        ("notes", "notes TEXT"),
    ])

    # Missing tables for legacy DBs (create_all handles fresh installs).
    if not inspector.has_table("device_units"):
        from app.models import DeviceUnit
        DeviceUnit.__table__.create(bind=engine, checkfirst=True)

    # Add indexes to existing databases without requiring a destructive rebuild.
    from app.models import OrderItem, Product
    for index in (*Product.__table__.indexes, *OrderItem.__table__.indexes):
        index.create(bind=engine, checkfirst=True)

# 1. Local Database (SQLite)
local_engine = create_engine(
    settings.local_database_url,
    connect_args={"check_same_thread": False, "timeout": 30}
)


@event.listens_for(local_engine, "connect")
def _configure_sqlite_connection(dbapi_connection, _connection_record):
    """Keep the desktop database responsive when sync and UI overlap."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
    except Exception:
        pass
    try:
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
    finally:
        cursor.close()


LocalSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=local_engine)


def init_local_db():
    """Create missing tables and patch legacy SQLite columns.

    Safe to call multiple times (idempotent). Used by desktop, web and scripts.
    """
    import app.models  # noqa: F401 - register all models on Base.metadata
    from app.models.base import Base

    Base.metadata.create_all(bind=local_engine)
    ensure_local_schema(local_engine)
    return local_engine

# 2. Neon Database (PostgreSQL)
neon_engine = None
NeonSessionLocal = None


def _build_neon_engine(url: str):
    return create_engine(
        url,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        pool_recycle=1800,
        connect_args={
            "sslmode": "require",
            "connect_timeout": 10,
        },
    )


if settings.NEON_DATABASE_URL:
    neon_engine = _build_neon_engine(settings.NEON_DATABASE_URL)
    NeonSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=neon_engine)

def get_local_db() -> Session:
    db = LocalSessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_neon_db() -> Session:
    if not NeonSessionLocal:
        raise ValueError("Neon DB is not configured. Set NEON_DATABASE_URL.")
    db = NeonSessionLocal()
    try:
        yield db
    finally:
        db.close()

def refresh_neon_connection():
    """Re-initialize Neon engine and session if URL changed in settings."""
    global neon_engine, NeonSessionLocal
    if settings.NEON_DATABASE_URL:
        neon_engine = _build_neon_engine(settings.NEON_DATABASE_URL)
        NeonSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=neon_engine)
    else:
        neon_engine = None
        NeonSessionLocal = None
