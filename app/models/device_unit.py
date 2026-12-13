from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
import uuid

from .base import Base, TimestampMixin


class DeviceUnit(Base, TimestampMixin):
    """Unidad física individual de un teléfono o equipo seminuevo."""

    __tablename__ = "device_units"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    product_id = Column(String, ForeignKey("products.id"), index=True, nullable=False)
    store_id = Column(String, index=True, nullable=False)

    imei1 = Column(String, index=True, nullable=True)
    imei2 = Column(String, index=True, nullable=True)
    serial_number = Column(String, index=True, nullable=True)
    storage = Column(String, nullable=True)
    color = Column(String, nullable=True)
    battery_health = Column(Integer, nullable=True)
    condition_grade = Column(String, nullable=True)
    condition_notes = Column(Text, nullable=True)
    functional_tests = Column(Text, nullable=True)  # JSON compacto, compatible con SQLite y Neon
    carrier = Column(String, nullable=True)
    is_unlocked = Column(Boolean, nullable=False, default=False)
    activation_lock = Column(Boolean, nullable=False, default=False)
    accessories = Column(Text, nullable=True)
    warranty_period = Column(String, nullable=True)
    purchase_price = Column(Float, nullable=True)
    sale_price = Column(Float, nullable=True)
    location = Column(String, nullable=True)
    image_path = Column(String, nullable=True)
    notes = Column(Text, nullable=True)

    status = Column(String, index=True, nullable=False, default="available")
    qr_token = Column(String, unique=True, index=True, nullable=False, default=lambda: uuid.uuid4().hex)

    product = relationship("Product", back_populates="device_units")
    order_items = relationship("OrderItem", back_populates="device_unit")
