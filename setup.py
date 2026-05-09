#!/usr/bin/env python3
"""
First-run setup: initialise vault directory structure and create the root account.
Run once after configuring config.json with your vault mount path.

Usage:
    python setup.py
"""

import getpass
import json
import secrets
import sys
from pathlib import Path


def main():
    config_path = Path(__file__).parent / "config.json"

    # ── Config ────────────────────────────────────────────────────────────────
    if not config_path.exists():
        vault_path = (
            input("Cryptomator vault mount path [/Volumes/helii]: ").strip()
            or "/Volumes/helii"
        )
        cfg = {
            "vault_path": vault_path,
            "jwt_secret": secrets.token_hex(32),
            "jwt_expire_minutes": 480,
            "app_port": 8000,
        }
        with open(config_path, "w") as f:
            json.dump(cfg, f, indent=2)
        print("  config.json created (JWT secret auto-generated)")
    else:
        with open(config_path) as f:
            cfg = json.load(f)
        if "replace-this" in cfg.get("jwt_secret", ""):
            cfg["jwt_secret"] = secrets.token_hex(32)
            with open(config_path, "w") as f:
                json.dump(cfg, f, indent=2)
            print("  JWT secret auto-generated and saved to config.json")

    # ── Vault check ───────────────────────────────────────────────────────────
    vault_path = Path(cfg["vault_path"])
    if not vault_path.exists():
        print(f"\nVault not found: {vault_path}")
        print("Unlock your Cryptomator vault first, then re-run this script.")
        sys.exit(1)

    # ── Directory structure ───────────────────────────────────────────────────
    (vault_path / "data" / "documents").mkdir(parents=True, exist_ok=True)
    (vault_path / "data" / "system").mkdir(parents=True, exist_ok=True)
    print(f"  Vault directories ready under {vault_path}/data/")

    # ── Dependency check ──────────────────────────────────────────────────────
    try:
        from services.auth_service import create_user, get_user, list_usernames
    except ImportError:
        print("\nDependencies missing. Run: pip install -r requirements.txt")
        sys.exit(1)

    # ── Root account ──────────────────────────────────────────────────────────
    users_file = vault_path / "data" / "system" / "users.json"
    root_exists = False

    if users_file.exists():
        with open(users_file) as f:
            existing = json.load(f)
        for u in existing.values():
            if u.get("is_root"):
                root_exists = True
                print(f"  Root account already exists: '{u['username']}'")
                break

    if not root_exists:
        print("\nCreate the root (admin) account:")
        username = input("  Username: ").strip()
        if not username:
            print("Username cannot be empty.")
            sys.exit(1)

        password = getpass.getpass("  Password (min 8 chars): ")
        confirm = getpass.getpass("  Confirm password: ")

        if password != confirm:
            print("Passwords do not match.")
            sys.exit(1)
        if len(password) < 8:
            print("Password must be at least 8 characters.")
            sys.exit(1)

        create_user(username, password, is_root=True)
        print(f"  Root account '{username}' created.")

    print(f"\nSetup complete.")
    print(f"Start the app:  ./start.sh")
    print(f"Open:           http://localhost:{cfg.get('app_port', 8000)}")


if __name__ == "__main__":
    main()
