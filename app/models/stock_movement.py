from sqlalchemy import Column, String, Integer, ForeignKey, Text
from sqlalchemy.orm import relationship
import uuid
from .base import Base, TimestampMixin


class StockMovement(Base, TimestampMixin):
    """Registro inmutable de cada cambio de stock (kardex/auditoría)."""

    __tablename__ = "stock_movements"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    product_id = Column(String, ForeignKey("products.id"), index=True, nullable=False)
    store_id = Column(String, index=True, nullable=False)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    movement_type = Column(String, nullable=False)  # entrada, salida, ajuste, conteo
    quantity = Column(Integer, nullable=False, default=0)  # delta aplicado (o stock final si es conteo)
    qty_before = Column(Integer, nullable=False, default=0)
    qty_after = Column(Integer, nullable=False, default=0)
    reason = Column(String, nullable=True)  # compra, venta manual, daño, devolución, corrección...
    reference = Column(String, nullable=True)  # order_id, factura, documento
    notes = Column(Text, nullable=True)

    product = relationship("Product", back_populates="stock_movements")
