from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from models.document import Document, DocumentCreate, DocumentMeta, DocumentUpdate
from routers.auth import get_current_user
from services.auth_service import get_session_key
from services.document_store import (
    create_document,
    delete_document,
    get_all_tags,
    get_document,
    list_documents,
    rebuild_index,
    update_document,
)

router = APIRouter()


def _key(username: str) -> bytes:
    """Resolve session doc key or raise 401 if session has expired."""
    key = get_session_key(username)
    if not key:
        raise HTTPException(
            status_code=401,
            detail="Session key not found — please log in again",
        )
    return key


@router.get("/", response_model=List[DocumentMeta])
def list_docs(
    search: Optional[str] = Query(None),
    tag: Optional[str] = Query(None),
    username: str = Depends(get_current_user),
):
    return list_documents(username, _key(username), tag=tag, search=search)


@router.get("/tags", response_model=List[str])
def list_tags(username: str = Depends(get_current_user)):
    return get_all_tags(username, _key(username))


@router.post("/reload")
def reload_index(username: str = Depends(get_current_user)):
    rebuild_index()
    return {"status": "index rebuilt"}


@router.get("/{doc_id}", response_model=Document)
def get_doc(doc_id: str, username: str = Depends(get_current_user)):
    doc = get_document(doc_id, username, _key(username))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.post("/", response_model=Document, status_code=201)
def create_doc(data: DocumentCreate, username: str = Depends(get_current_user)):
    return create_document(data, username, _key(username))


@router.put("/{doc_id}", response_model=Document)
def update_doc(
    doc_id: str,
    data: DocumentUpdate,
    username: str = Depends(get_current_user),
):
    doc = update_document(doc_id, data, username, _key(username))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{doc_id}")
def delete_doc(doc_id: str, username: str = Depends(get_current_user)):
    if not delete_document(doc_id, username):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "deleted"}
