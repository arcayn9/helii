"""
File-based document store with AES-256-GCM encryption.

On-disk format per document ({id}.json):
{
    "id": str,
    "owner": str,          # plaintext — needed for ownership check without decryption
    "created_at": str,
    "updated_at": str,
    "payload": str         # hex: AES-256-GCM({title, body, tags} as JSON)
}

The startup index loads only unencrypted envelope fields (id, owner, timestamps).
Title and tags are decrypted on demand, per-request.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from models.document import Document, DocumentCreate, DocumentFile, DocumentMeta, DocumentUpdate
from services.encryption import decrypt_payload, encrypt_payload
from services.vault import require_vault
from config import settings

# Startup index: id -> DocumentFile (payload not decrypted)
_index: Dict[str, DocumentFile] = {}


# ── Index ─────────────────────────────────────────────────────────────────────

def rebuild_index() -> None:
    global _index
    _index = {}
    if not settings.documents_path.exists():
        return
    for f in settings.documents_path.glob("*.json"):
        try:
            with open(f) as fh:
                data = json.load(fh)
            env = DocumentFile(**data)
            _index[env.id] = env
        except Exception:
            pass


# ── Internal helpers ──────────────────────────────────────────────────────────

def _doc_path(doc_id: str) -> Path:
    return settings.documents_path / f"{doc_id}.json"


def _save(doc: Document, doc_key: bytes) -> None:
    settings.documents_path.mkdir(parents=True, exist_ok=True)
    inner = json.dumps({"title": doc.title, "body": doc.body, "tags": doc.tags})
    envelope = DocumentFile(
        id=doc.id,
        owner=doc.owner,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        payload=encrypt_payload(inner, doc_key),
    )
    with open(_doc_path(doc.id), "w") as f:
        json.dump(envelope.model_dump(mode="json"), f, indent=2, default=str)
    _index[doc.id] = envelope


def _decrypt(env: DocumentFile, doc_key: bytes) -> Document:
    inner = json.loads(decrypt_payload(env.payload, doc_key))
    return Document(
        id=env.id,
        owner=env.owner,
        title=inner["title"],
        body=inner.get("body", ""),
        tags=inner.get("tags", []),
        created_at=env.created_at,
        updated_at=env.updated_at,
    )


# ── Public API ────────────────────────────────────────────────────────────────

def list_documents(
    username: str,
    doc_key: bytes,
    tag: Optional[str] = None,
    search: Optional[str] = None,
) -> List[DocumentMeta]:
    require_vault()
    results = []
    for env in _index.values():
        if env.owner != username:
            continue
        try:
            doc = _decrypt(env, doc_key)
        except Exception:
            continue
        if tag and tag not in doc.tags:
            continue
        if search:
            q = search.lower()
            if (
                q not in doc.title.lower()
                and not any(q in t.lower() for t in doc.tags)
                and q not in doc.body.lower()
            ):
                continue
        results.append(
            DocumentMeta(
                id=doc.id,
                title=doc.title,
                tags=doc.tags,
                created_at=doc.created_at,
                updated_at=doc.updated_at,
            )
        )
    return sorted(results, key=lambda d: d.updated_at, reverse=True)


def get_document(doc_id: str, username: str, doc_key: bytes) -> Optional[Document]:
    require_vault()
    env = _index.get(doc_id)
    if not env or env.owner != username:
        return None
    return _decrypt(env, doc_key)


def create_document(data: DocumentCreate, username: str, doc_key: bytes) -> Document:
    require_vault()
    now = datetime.utcnow()
    doc = Document(
        id=str(uuid.uuid4()),
        owner=username,
        title=data.title,
        body=data.body,
        tags=data.tags,
        created_at=now,
        updated_at=now,
    )
    _save(doc, doc_key)
    return doc


def update_document(
    doc_id: str,
    data: DocumentUpdate,
    username: str,
    doc_key: bytes,
) -> Optional[Document]:
    require_vault()
    doc = get_document(doc_id, username, doc_key)
    if not doc:
        return None
    if data.title is not None:
        doc.title = data.title
    if data.body is not None:
        doc.body = data.body
    if data.tags is not None:
        doc.tags = data.tags
    doc.updated_at = datetime.utcnow()
    _save(doc, doc_key)
    return doc


def delete_document(doc_id: str, username: str) -> bool:
    require_vault()
    env = _index.get(doc_id)
    if not env or env.owner != username:
        return False
    _doc_path(doc_id).unlink(missing_ok=True)
    _index.pop(doc_id, None)
    return True


def get_all_tags(username: str, doc_key: bytes) -> List[str]:
    tags: set = set()
    for env in _index.values():
        if env.owner != username:
            continue
        try:
            doc = _decrypt(env, doc_key)
            tags.update(doc.tags)
        except Exception:
            pass
    return sorted(tags)
