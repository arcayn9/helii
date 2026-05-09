"""
Encryption primitives for hélii.

Key hierarchy:
  user password
      │
      ▼  PBKDF2-HMAC-SHA256 (600k iterations, per-user salt)
  wrap key (32 bytes)
      │
      ▼  AES-256-GCM decrypt
  doc key (32 bytes, random, unique per user)
      │
      ▼  AES-256-GCM encrypt/decrypt
  document payload (title + body + tags as JSON)
"""

import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

PBKDF2_ITERATIONS = 600_000
KEY_LEN = 32   # AES-256
NONCE_LEN = 12  # GCM standard nonce


def derive_wrap_key(password: str, salt: bytes) -> bytes:
    """Derive a 32-byte wrap key from a password and salt via PBKDF2."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_LEN,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode("utf-8"))


def generate_doc_key() -> bytes:
    """Generate a random 32-byte document encryption key."""
    return os.urandom(KEY_LEN)


def generate_salt() -> bytes:
    """Generate a random 32-byte PBKDF2 salt."""
    return os.urandom(32)


def wrap_key(doc_key: bytes, wrap_key_bytes: bytes) -> str:
    """
    Encrypt doc_key with wrap_key using AES-256-GCM.
    Returns hex string: nonce (12 bytes) + ciphertext.
    """
    aesgcm = AESGCM(wrap_key_bytes)
    nonce = os.urandom(NONCE_LEN)
    ct = aesgcm.encrypt(nonce, doc_key, None)
    return (nonce + ct).hex()


def unwrap_key(encrypted_hex: str, wrap_key_bytes: bytes) -> bytes:
    """
    Decrypt doc_key. Raises ValueError on wrong key or corrupted data.
    """
    raw = bytes.fromhex(encrypted_hex)
    nonce, ct = raw[:NONCE_LEN], raw[NONCE_LEN:]
    aesgcm = AESGCM(wrap_key_bytes)
    try:
        return aesgcm.decrypt(nonce, ct, None)
    except Exception:
        raise ValueError("Key decryption failed — wrong password or corrupted data")


def encrypt_payload(data: str, doc_key: bytes) -> str:
    """
    Encrypt a UTF-8 string with AES-256-GCM.
    Returns hex string: nonce (12 bytes) + ciphertext.
    """
    aesgcm = AESGCM(doc_key)
    nonce = os.urandom(NONCE_LEN)
    ct = aesgcm.encrypt(nonce, data.encode("utf-8"), None)
    return (nonce + ct).hex()


def decrypt_payload(hex_data: str, doc_key: bytes) -> str:
    """
    Decrypt a hex-encoded AES-256-GCM payload.
    Returns UTF-8 string. Raises ValueError on failure.
    """
    raw = bytes.fromhex(hex_data)
    nonce, ct = raw[:NONCE_LEN], raw[NONCE_LEN:]
    aesgcm = AESGCM(doc_key)
    try:
        return aesgcm.decrypt(nonce, ct, None).decode("utf-8")
    except Exception:
        raise ValueError("Decryption failed — wrong key or corrupted data")
