"""
User management and session key store.

users.json schema per entry:
{
    "username": str,
    "hashed_password": str,       # bcrypt
    "pbkdf2_salt": str,           # hex, 32 bytes
    "doc_key_encrypted": str,     # hex: AES-GCM(wrap_key, doc_key)
    "is_root": bool
}

Session keys (_session_keys) live in process memory only.
They are populated on login and cleared on logout or server restart.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from passlib.context import CryptContext

from config import settings
from services.encryption import (
    derive_wrap_key,
    generate_doc_key,
    generate_salt,
    unwrap_key,
    wrap_key,
)

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

# In-memory session key store: username -> decrypted doc_key bytes
# Populated on login, cleared on logout or server restart.
_session_keys: Dict[str, bytes] = {}


@dataclass
class AuthUser:
    username: str
    hashed_password: str
    pbkdf2_salt: str
    doc_key_encrypted: str
    is_root: bool = False


def _users_path() -> Path:
    return settings.system_path / "users.json"


def _load_raw() -> dict:
    p = _users_path()
    if not p.exists():
        return {}
    with open(p) as f:
        return json.load(f)


def _save_raw(users: dict) -> None:
    settings.system_path.mkdir(parents=True, exist_ok=True)
    with open(_users_path(), "w") as f:
        json.dump(users, f, indent=2)


def _to_auth_user(data: dict) -> AuthUser:
    return AuthUser(
        username=data["username"],
        hashed_password=data["hashed_password"],
        pbkdf2_salt=data["pbkdf2_salt"],
        doc_key_encrypted=data["doc_key_encrypted"],
        is_root=data.get("is_root", False),
    )


# ── Public API ────────────────────────────────────────────────────────────────

def users_exist() -> bool:
    return bool(_load_raw())


def get_user(username: str) -> Optional[AuthUser]:
    return _to_auth_user(data) if (data := _load_raw().get(username)) else None


def list_usernames() -> List[str]:
    return list(_load_raw().keys())


def authenticate_user(username: str, password: str) -> Optional[AuthUser]:
    """
    Verify credentials, derive doc key, store in session.
    Returns AuthUser on success, None on failure.
    """
    user = get_user(username)
    if not user:
        return None
    if not pwd_ctx.verify(password, user.hashed_password):
        return None
    salt = bytes.fromhex(user.pbkdf2_salt)
    wk = derive_wrap_key(password, salt)
    try:
        doc_key = unwrap_key(user.doc_key_encrypted, wk)
    except ValueError:
        return None
    _session_keys[username] = doc_key
    return user


def get_session_key(username: str) -> Optional[bytes]:
    """Return the in-memory doc key for an active session, or None."""
    return _session_keys.get(username)


def clear_session_key(username: str) -> None:
    _session_keys.pop(username, None)


def create_user(username: str, password: str, is_root: bool = False) -> AuthUser:
    """
    Create a new user with a freshly generated doc key.
    Raises ValueError if username already exists.
    """
    users = _load_raw()
    if username in users:
        raise ValueError(f"User '{username}' already exists")
    salt = generate_salt()
    wk = derive_wrap_key(password, salt)
    doc_key = generate_doc_key()
    record = {
        "username": username,
        "hashed_password": pwd_ctx.hash(password),
        "pbkdf2_salt": salt.hex(),
        "doc_key_encrypted": wrap_key(doc_key, wk),
        "is_root": is_root,
    }
    users[username] = record
    _save_raw(users)
    return _to_auth_user(record)


def change_password(username: str, old_password: str, new_password: str) -> bool:
    """
    Re-wrap the existing doc key under a new password-derived key.
    Old documents remain fully accessible after the change.
    Returns False if old_password is wrong.
    """
    user = get_user(username)
    if not user or not pwd_ctx.verify(old_password, user.hashed_password):
        return False

    # Decrypt doc key with old credentials
    old_salt = bytes.fromhex(user.pbkdf2_salt)
    old_wk = derive_wrap_key(old_password, old_salt)
    try:
        doc_key = unwrap_key(user.doc_key_encrypted, old_wk)
    except ValueError:
        return False

    # Re-wrap with new password (fresh salt for forward secrecy)
    new_salt = generate_salt()
    new_wk = derive_wrap_key(new_password, new_salt)

    users = _load_raw()
    users[username]["hashed_password"] = pwd_ctx.hash(new_password)
    users[username]["pbkdf2_salt"] = new_salt.hex()
    users[username]["doc_key_encrypted"] = wrap_key(doc_key, new_wk)
    _save_raw(users)

    # Keep session active with existing key
    _session_keys[username] = doc_key
    return True
