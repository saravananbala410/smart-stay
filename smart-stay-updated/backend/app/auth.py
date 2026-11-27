"""
auth.py - JWT Authentication + Pure Bcrypt Password Hashing (Bypassing Passlib Bug)
"""

from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
import bcrypt  # 👈 Pure bcrypt direct-ah dependency-ah use panrom
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY  = os.getenv("SECRET_KEY", "your-super-secret-key-change-in-production")
if os.getenv("APP_ENV", "development").lower() == "production" and (
    len(SECRET_KEY) < 32 or "change-in-production" in SECRET_KEY
):
    raise RuntimeError("A strong SECRET_KEY (32+ characters) is required in production")
ALGORITHM   = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

bearer_scheme = HTTPBearer(auto_error=False)

# ─────────────────────────────────────────
# Password helpers (Pure Bcrypt Implementation)
# ─────────────────────────────────────────
def hash_password(password: str) -> str:
    # String-ah byte-ah maத்தி, direct-ah salt sethu hash panrom
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')  # Database-la store panna string-ah tharom

def verify_password(plain: str, hashed: str) -> bool:
    try:
        # Older bcrypt releases accepted longer passwords by truncating at 72 bytes.
        plain_bytes = plain.encode('utf-8')[:72]
        hashed_bytes = hashed.encode('utf-8')
        return bcrypt.checkpw(plain_bytes, hashed_bytes)
    except Exception:
        return False

# ─────────────────────────────────────────
# JWT helpers
# ─────────────────────────────────────────
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

# ─────────────────────────────────────────
# Dependency: Get current logged-in hostel admin
# ─────────────────────────────────────────
def get_current_hostel(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    token = credentials.credentials if credentials else None
    payload = decode_token(token) if token else None

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token. Please login again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    hostel_id = payload.get("hostel_id")
    hostel = db.query(models.Hostel).filter(models.Hostel.hostel_id == hostel_id).first()

    if not hostel:
        raise HTTPException(status_code=404, detail="Hostel not found")

    return hostel
