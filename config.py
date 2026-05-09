import json
from pathlib import Path


class Settings:
    def __init__(self):
        config_path = Path(__file__).parent / "config.json"
        with open(config_path) as f:
            cfg = json.load(f)
        self.vault_path = Path(cfg.get("vault_path", "/Volumes/helii"))
        self.jwt_secret = cfg.get("jwt_secret", "change-me")
        self.jwt_expire_minutes = int(cfg.get("jwt_expire_minutes", 480))
        self.app_port = int(cfg.get("app_port", 8000))
        self.documents_path = self.vault_path / "data" / "documents"
        self.system_path = self.vault_path / "data" / "system"


settings = Settings()
