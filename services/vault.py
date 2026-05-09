from fastapi import HTTPException
from config import settings


def check_vault() -> bool:
    return settings.vault_path.exists() and settings.documents_path.exists()


def require_vault() -> None:
    if not check_vault():
        raise HTTPException(
            status_code=503,
            detail="Vault is locked or inaccessible. Unlock your Cryptomator vault and try again.",
        )
