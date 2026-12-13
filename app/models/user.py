from sqlalchemy import Column, String, Boolean, text
from sqlalchemy.orm import relationship
import uuid
from .base import Base, TimestampMixin

class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String)
    profile_picture = Column(String) # Path to local image
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False, default="technician") # admin, technician
    store_id = Column(String, default="JCEL") # "JCEL", "JCEL 2", "JCEL 3"
    is_active = Column(Boolean, default=True)

    orders = relationship("Order", back_populates="user")
