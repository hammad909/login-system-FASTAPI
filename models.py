from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from db import Base
from sqlalchemy.orm import relationship

class User(Base):
    __tablename__ = "users"

    id         = Column(Integer, primary_key=True, index=True)
    email      = Column(String, unique=True, index=True, nullable=False)
    password   = Column(String, nullable=False)
    full_name  = Column(String, nullable=True)
    phone      = Column(String, nullable=True)
    role       = Column(String, default="user", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    #  RELATIONS
    sessions = relationship("Session", back_populates="user", cascade="all, delete")
    otps     = relationship("OTP", back_populates="user", cascade="all, delete")

class Session(Base):
    __tablename__ = "sessions"

    id            = Column(Integer, primary_key=True, index=True)

    #  RELATION (IMPORTANT CHANGE)
    user_id       = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    refresh_token = Column(String, unique=True, nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)
    expires_at    = Column(DateTime, nullable=False)

    # 🔥 BACK REFERENCE
    user = relationship("User", back_populates="sessions")


class OTP(Base):
    __tablename__ = "otp"

    id         = Column(Integer, primary_key=True, index=True)

    #  RELATION
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    code       = Column(String, nullable=False)
    data       = Column(Text)   # optional now (can even remove later)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="otps")