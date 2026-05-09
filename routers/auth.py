from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from config import settings
from models.user import PasswordChange, TokenResponse, UserLogin
from services.auth_service import authenticate_user, change_password, clear_session_key

router = APIRouter()
security = HTTPBearer()


# ── Token helpers (used by other routers via import) ──────────────────────────

def create_token(username: str, is_root: bool) -> str:
    exp = datetime.utcnow() + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode(
        {"sub": username, "is_root": is_root, "exp": exp},
        settings.jwt_secret,
        algorithm="HS256",
    )


def _decode(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> str:
    return _decode(creds.credentials)["sub"]


def get_current_payload(creds: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    return _decode(creds.credentials)


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin):
    user = authenticate_user(data.username, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(
        access_token=create_token(user.username, user.is_root),
        is_root=user.is_root,
    )


@router.post("/logout")
def logout(username: str = Depends(get_current_user)):
    clear_session_key(username)
    return {"status": "logged out"}


@router.get("/me")
def me(payload: dict = Depends(get_current_payload)):
    return {"username": payload["sub"], "is_root": payload.get("is_root", False)}


@router.put("/password")
def update_password(
    data: PasswordChange,
    username: str = Depends(get_current_user),
):
    if len(data.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    if not change_password(username, data.old_password, data.new_password):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    return {"status": "password updated"}
