from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field
import uuid


class DocumentFile(BaseModel):
    """On-disk format. payload is AES-256-GCM encrypted JSON of {title, body, tags}."""
    id: str
    owner: str          # plaintext — required for ownership queries without decryption
    created_at: datetime
    updated_at: datetime
    payload: str        # hex string: 12-byte GCM nonce + ciphertext


class Document(BaseModel):
    """Decrypted in-memory representation."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    owner: str
    title: str
    body: str = ""
    tags: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class DocumentCreate(BaseModel):
    title: str
    body: str = ""
    tags: List[str] = []


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    tags: Optional[List[str]] = None


class DocumentMeta(BaseModel):
    """Decrypted metadata for sidebar listing."""
    id: str
    title: str
    tags: List[str]
    created_at: datetime
    updated_at: datetime
