from sqlalchemy.orm import DeclarativeBase
from datetime import datetime
from sqlalchemy import DateTime, Column, Integer

class Base(DeclarativeBase):
    pass

class TimestampMixin:
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    # Sync status
    last_synced_at = Column(DateTime, nullable=True)
