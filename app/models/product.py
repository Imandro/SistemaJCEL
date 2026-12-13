from sqlalchemy import Boolean, Column, Float, Index, Integer, String, Text
from sqlalchemy.orm import relationship
import uuid
from .base import Base, TimestampMixin

class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_store_active_category", "store_id", "is_active", "category"),
        Index("ix_products_store_stock", "store_id", "stock_quantity"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, index=True, nullable=False)
    description = Column(String)
    sku = Column(String, unique=False, index=True)
    barcode = Column(String, unique=False, index=True)
    imei = Column(String, unique=False, index=True)
    category = Column(String, default="general") # e.g., "cellphone", "spare_part", "accessory"
    brand = Column(String, nullable=True)  # Marca (Apple, Samsung, etc.)
    supplier = Column(String, nullable=True)  # Proveedor
    location = Column(String, nullable=True)  # Ubicación física (estante, bodega)
    notes = Column(Text, nullable=True)  # Notas internas
    price = Column(Float, nullable=False, default=0.0)
    purchase_price = Column(Float, nullable=False, default=0.0)
    stock_quantity = Column(Integer, nullable=False, default=0)
    min_stock = Column(Integer, nullable=False, default=5)  # Umbral de reposición
    store_id = Column(String, index=True, nullable=False) # e.g., "JCEL", "JCEL 2", "JCEL 3"
    currency = Column(String, default="NIO") # "NIO" or "USD"
    image_path = Column(String, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)  # Archivado = False

    order_items = relationship("OrderItem", back_populates="product")
    stock_movements = relationship("StockMovement", back_populates="product")
    device_units = relationship("DeviceUnit", back_populates="product")
