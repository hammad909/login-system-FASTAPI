from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


# ─── Request schemas ──────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    """Direct password registration (no OTP)."""
    email:     EmailStr
    password:  str
    full_name: Optional[str] = None
    phone:     Optional[str] = None
    role:      Optional[str] = "user"


class UserLogin(BaseModel):
    email:    EmailStr
    password: str


class TokenRefresh(BaseModel):
    refresh_token: str


class RegisterWithOTP(BaseModel):
    """OTP registration — includes profile fields carried through the OTP data blob."""
    email:     EmailStr
    password:  str
    full_name: Optional[str] = None
    phone:     Optional[str] = None
    role:      Optional[str] = "user"


class OTPVerify(BaseModel):
    email: EmailStr
    otp:   str


# ─── Response schemas ─────────────────────────────────────────────────────────

class UserProfile(BaseModel):
    """Returned by GET /user/me."""
    id:         int
    email:      str
    full_name:  Optional[str]
    phone:      Optional[str]
    role:       str
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str = "bearer"


 
class GoogleLogin(BaseModel):
    id_token: str   