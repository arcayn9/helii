from typing import List

from fastapi import APIRouter, Depends, HTTPException

from models.user import CreateUserRequest, UserSummary
from routers.auth import get_current_payload
from services.auth_service import create_user, get_user, list_usernames

router = APIRouter()


# ── Root guard ────────────────────────────────────────────────────────────────

def require_root(payload: dict = Depends(get_current_payload)) -> str:
    if not payload.get("is_root"):
        raise HTTPException(status_code=403, detail="Root access required")
    return payload["sub"]


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/users", response_model=List[UserSummary])
def list_users(_: str = Depends(require_root)):
    """List all registered usernames. Root only."""
    result = []
    for name in list_usernames():
        u = get_user(name)
        if u:
            result.append(UserSummary(username=u.username, is_root=u.is_root))
    return result


@router.post("/users", status_code=201)
def create_new_user(data: CreateUserRequest, _: str = Depends(require_root)):
    """
    Create a new non-root account. Root only.
    The new user must change their password on first login.
    """
    if len(data.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    try:
        create_user(data.username, data.password, is_root=False)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {"status": "created", "username": data.username}
