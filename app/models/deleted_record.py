from sqlalchemy import Column, String, DateTime
from datetime import datetime
import uuid

from .base import Base


class DeletedRecord(Base):
    """Tombstone local: registra borrados físicos para propagarlos a Neon.

    Solo existe en SQLite. El sync lo consume y lo elimina una vez aplicado.
    """

    __tablename__ = "deleted_records"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    entity = Column(String, nullable=False, index=True)  # product, order, ...
    entity_id = Column(String, nullable=False, index=True)
    deleted_at = Column(DateTime, nullable=False, default=datetime.utcnow)
