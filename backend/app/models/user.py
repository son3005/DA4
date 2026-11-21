from datetime import datetime
from typing import Optional
from sqlalchemy import String, TIMESTAMP, Boolean, Integer, Column, func
from app.db.database import Base


class User(Base):
    """
    Quản lý thông tin người dùng trong hệ thống GLPO.
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
