from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from routers import admin, auth, documents
from services.document_store import rebuild_index


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        rebuild_index()
        print(f"[startup] Envelope index loaded from {settings.vault_path}")
    except Exception as e:
        print(f"[startup] Vault not accessible at startup: {e}")
    yield


app = FastAPI(title="hélii", lifespan=lifespan)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(documents.router, prefix="/api/documents", tags=["documents"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    return FileResponse("static/index.html")
