from sqlalchemy import Column, String, Float, Boolean, DateTime, ForeignKey, Text
import uuid

from .base import Base, TimestampMixin


class Portability(Base, TimestampMixin):
    """Solicitud de portabilidad numérica (número a portar entre operadores)."""

    __tablename__ = "portabilities"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    store_id = Column(String, index=True, nullable=False)  # JCEL, JCEL 2, JCEL 3
    user_id = Column(String, ForeignKey("users.id"), nullable=True)

    customer_name = Column(String, nullable=False)
    phone_number = Column(String, nullable=False, index=True)
    current_operator = Column(String, nullable=True)  # Operador de origen
    target_operator = Column(String, nullable=True)  # Operador destino
    id_number = Column(String, nullable=True)  # Cédula / identificación

    # pending, in_progress, completed, cancelled
    status = Column(String, default="pending", index=True)
    folio = Column(String, nullable=True)  # Número de trámite / folio

    amount = Column(Float, default=0.0)
    currency = Column(String, default="NIO")  # "NIO" or "USD"
    payment_method = Column(String, default="Efectivo")

    notes = Column(Text, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    is_deleted = Column(Boolean, default=False)
