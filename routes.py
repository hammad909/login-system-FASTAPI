import json
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from typing import Optional
from google_verify import verify_google_token
import models
import schemas
import auth
from db import SessionLocal
from email_sender import send_otp_email

router = APIRouter(prefix="/user", tags=["User"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Helper: resolve current user from Bearer token ──────────────────────────

def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> models.User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    token = authorization.split(" ", 1)[1]
    email = auth.verify_access_token(token)
    if email is None:
        raise HTTPException(status_code=401, detail="Invalid or expired access token")

    user = db.query(models.User).filter(models.User.email == email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    return user


# ─── GET /user/me ─────────────────────────────────────────────────────────────

@router.get("/me", response_model=schemas.UserProfile)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user


# ─── POST /user/register ──────────────────────────────────────────────────────

@router.post("/register")
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(models.User.email == user.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")

    hashed = auth.hash_password(user.password)
    new_user = models.User(
        email=user.email,
        password=hashed,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role or "user",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User created"}


# ─── POST /user/login ─────────────────────────────────────────────────────────

@router.post("/login", response_model=schemas.TokenResponse)
def login(user: schemas.UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()

    if not db_user or not auth.verify_password(user.password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token  = auth.create_access_token({"sub": db_user.email})
    refresh_token = auth.create_refresh_token({"sub": db_user.email})

    session = models.Session(
        user_id=db_user.id,                                   # ← was user_email
        refresh_token=refresh_token,
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(session)
    db.commit()

    return {
        "access_token":  access_token,
        "refresh_token": refresh_token,
        "token_type":    "bearer",
    }


# ─── POST /user/refresh ───────────────────────────────────────────────────────

@router.post("/refresh", response_model=schemas.TokenResponse)
def refresh_token(data: schemas.TokenRefresh, db: Session = Depends(get_db)):
    email = auth.verify_refresh_token(data.refresh_token)
    if email is None:
        raise HTTPException(status_code=401, detail="Invalid token")

    session = db.query(models.Session).filter(
        models.Session.refresh_token == data.refresh_token
    ).first()
    if not session:
        raise HTTPException(status_code=401, detail="Session not found")

    if session.expires_at < datetime.utcnow():
        db.delete(session)
        db.commit()
        raise HTTPException(status_code=401, detail="Session expired, please log in again")

    user_id = session.user_id                                 # ← capture before delete
    db.delete(session)
    db.commit()

    new_access  = auth.create_access_token({"sub": email})
    new_refresh = auth.create_refresh_token({"sub": email})

    new_session = models.Session(
        user_id=user_id,                                      # ← was user_email=email
        refresh_token=new_refresh,
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(new_session)
    db.commit()

    return {
        "access_token":  new_access,
        "refresh_token": new_refresh,
        "token_type":    "bearer",
    }


# ─── POST /user/request-otp ───────────────────────────────────────────────────

@router.post("/request-otp")
def request_otp(data: schemas.RegisterWithOTP, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(models.User.email == data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")

    otp_code = auth.generate_otp()

    # Remove any stale pending OTP for this email (stored in data blob)
    db.query(models.OTP).filter(
        models.OTP.user_id == None,                           # ← unverified OTPs have no user yet
        models.OTP.data.contains(data.email),                 # ← match by email inside JSON blob
    ).delete(synchronize_session=False)

    hashed_password = auth.hash_password(data.password)

    otp = models.OTP(
        user_id=None,                                         # ← no user yet; created on verify
        code=otp_code,
        data=json.dumps({
            "email":     data.email,
            "password":  hashed_password,
            "full_name": data.full_name,
            "phone":     data.phone,
            "role":      data.role or "user",
        }),
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    )
    db.add(otp)
    db.commit()

    try:
        send_otp_email(to_email=data.email, otp_code=otp_code)
    except RuntimeError as e:
        db.delete(otp)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "OTP sent to your email"}


# ─── POST /user/verify-otp ────────────────────────────────────────────────────

@router.post("/verify-otp", response_model=schemas.TokenResponse)
def verify_otp(data: schemas.OTPVerify, db: Session = Depends(get_db)):
    # OTP rows have no user_id yet — match by code + email inside the JSON blob
    otp_record = db.query(models.OTP).filter(
        models.OTP.user_id == None,
        models.OTP.code    == data.otp,
        models.OTP.data.contains(data.email),                 # ← email lives in the blob
    ).first()

    if not otp_record:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    if otp_record.expires_at < datetime.utcnow():
        db.delete(otp_record)
        db.commit()
        raise HTTPException(status_code=400, detail="OTP expired, please request a new one")

    stored = json.loads(otp_record.data)

    db.delete(otp_record)
    db.commit()

    existing = db.query(models.User).filter(models.User.email == data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="User already registered")

    user = models.User(
        email=stored["email"],
        password=stored["password"],
        full_name=stored.get("full_name"),
        phone=stored.get("phone"),
        role=stored.get("role", "user"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    access_token  = auth.create_access_token({"sub": user.email})
    refresh_token = auth.create_refresh_token({"sub": user.email})

    session = models.Session(
        user_id=user.id,                                      # ← was user_email
        refresh_token=refresh_token,
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(session)
    db.commit()

    return {
        "access_token":  access_token,
        "refresh_token": refresh_token,
        "token_type":    "bearer",
    }


# ─── POST /logout ────────────────────────────────────────────────────
@router.post("/logout")
def logout(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    token = authorization.split(" ")[1]
    email = auth.verify_access_token(token)

    session = db.query(models.Session).filter(
        models.Session.refresh_token == token
    ).first()

    if session:
        db.delete(session)
        db.commit()

    return {"message": "Logged out"}

# ─── POST /google one-tap ────────────────────────────────────────────────────
@router.post("/google-login", response_model=schemas.TokenResponse)
def google_login(data: schemas.GoogleLogin, db: Session = Depends(get_db)):

    google_data = verify_google_token(data.id_token)
    if not google_data:
        raise HTTPException(status_code=401, detail="Invalid Google token")

    email = google_data["email"]
    name  = google_data.get("name")

    user = db.query(models.User).filter(models.User.email == email).first()

    # CREATE USER IF NOT EXISTS
    if not user:
        user = models.User(
            email=email,
            password="",  # no password for Google users
            full_name=name,
            role="user"
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    # LOGIN FLOW
    access_token  = auth.create_access_token({"sub": user.email})
    refresh_token = auth.create_refresh_token({"sub": user.email})

    session = models.Session(
        user_id=user.id,
        refresh_token=refresh_token,
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(session)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }