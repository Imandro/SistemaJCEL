from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship
import uuid
from .base import Base, TimestampMixin

class Order(Base, TimestampMixin):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"))
    customer_name = Column(String, nullable=False)
    status = Column(String, default="pending") # pending, repair_in_progress, completed, cancelled
    payment_method = Column(String, default="Cash") # Cash, Card, Transfer
    total_amount = Column(Float, default=0.0)
    advance_payment = Column(Float, default=0.0) # Down payment for repairs
    expected_delivery = Column(DateTime, nullable=True) # For repairs
    is_repair = Column(Boolean, default=False) # New field to flag repair orders
    store_id = Column(String, index=True, nullable=False) # e.g., "JCEL", "JCEL 2", "JCEL 3"
    currency = Column(String, default="NIO") # "NIO" or "USD"
    seller_name = Column(String, nullable=True)  # Optional display name for who assisted (invoice / reports)
    is_deleted = Column(Boolean, default=False)

    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")

class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        Index("ix_order_items_order_id", "order_id"),
        Index("ix_order_items_product_id", "product_id"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id = Column(String, ForeignKey("orders.id"))
    product_id = Column(String, ForeignKey("products.id"))
    device_unit_id = Column(String, ForeignKey("device_units.id"), nullable=True, index=True)
    custom_name = Column(String, nullable=True) # Override name for repairs/specials
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False)
    
    # Optional physical attributes for devices
    color = Column(String, nullable=True)
    storage = Column(String, nullable=True)
    battery_health = Column(String, nullable=True)
    condition = Column(String, nullable=True)
    fault = Column(String, nullable=True) # Reported fault for repairs
    imei_serial = Column(String, nullable=True) # Unique device identifier
    passcode = Column(String, nullable=True) # Device passcode/PIN
    accessories = Column(String, nullable=True) # Included accessories
    
    # Optional recharge attributes
    is_recharge = Column(Boolean, default=False)
    operator = Column(String, nullable=True)
    phone_number = Column(String, nullable=True)
    
    # Warranty Info
    warranty_period = Column(String, nullable=True) # e.g., "30 días", "1 año"

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")
    device_unit = relationship("DeviceUnit", back_populates="order_items")
