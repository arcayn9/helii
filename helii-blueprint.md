# hélii — Engineering Blueprint (v2)

> Use this document to reconstruct, extend, or hand off the codebase to any coding assistant.
> Each section is self-contained and can be executed independently.

---

## 1. Project Overview

A locally-hosted private journal with two layers of encryption:
1. **Cryptomator** — encrypts the entire vault directory (AES-256-GCM, filenames included)
2. **App-level encryption** — each document's content is encrypted with a per-user AES-256-GCM key before being written to vault files

All data lives inside the Cryptomator vault. Locking the vault makes everything inaccessible. The server binds to `127.0.0.1` only.

**Primary design constraints:**
- Zero cloud dependency; zero cost
- Document keys never written to disk in plaintext
- No user can access another user's documents — not even root
- Password changes preserve access to existing documents

---

## 2. Technology Stack

| Layer | Technology | Version | Notes |
|---|---|---|---|
| Runtime | Python | 3.11+ | |
| Web framework | FastAPI | 0.111.0 | |
| ASGI server | Uvicorn | 0.30.0 | |
| Encryption | cryptography | ≥42.0.0 | AES-256-GCM, PBKDF2 |
| Auth tokens | python-jose | 3.3.0 | HS256 JWT |
| Password hashing | passlib[bcrypt] | 1.7.4 | |
| Data models | Pydantic | 2.7.0 | V2 API |
| Markdown editor | EasyMDE | Vendored in `static/vendor/` | |
| Markdown renderer | marked.js | Vendored in `static/vendor/` | |
| Frontend | Vanilla JS | ES2020 | No build step |

---

## 3. Repository Structure

```
helii/
├── main.py                   # FastAPI app, lifespan, router registration, SPA fallback
├── config.py                 # Settings class — reads config.json
├── config.json               # Runtime config (gitignored)
├── config.example.json       # Safe template for git
├── setup.py                  # First-run: vault dirs + root account creation
├── start.sh                  # Starts uvicorn on localhost:port
├── requirements.txt
├── .gitignore
├── README.md
│
├── models/
│   ├── document.py           # DocumentFile, Document, DocumentCreate, DocumentUpdate, DocumentMeta
│   └── user.py               # UserLogin, PasswordChange, TokenResponse, UserSummary, CreateUserRequest
│
├── services/
│   ├── encryption.py         # AES-256-GCM primitives + PBKDF2 key derivation
│   ├── auth_service.py       # User CRUD, session key store, password change
│   ├── document_store.py     # Encrypted file-based CRUD + in-memory envelope index
│   └── vault.py              # Vault availability check; raises 503 if inaccessible
│
├── routers/
│   ├── auth.py               # /api/auth — login, logout, me, password change
│   ├── documents.py          # /api/documents — full CRUD + search + tags
│   └── admin.py              # /api/admin — root-only user management
│
└── static/
    ├── index.html            # SPA shell
    ├── app.js                # All frontend logic (state, render, API calls)
    └── style.css             # Dark theme
```

---

## 4. Encryption Architecture

### 4.1 Key Hierarchy

```
User password
    │
    │  PBKDF2-HMAC-SHA256
    │  iterations: 600,000
    │  salt: 32 random bytes (per user, stored in users.json)
    │  output: 32 bytes
    ▼
Wrap key (ephemeral — derived on login, discarded after unwrapping)
    │
    │  AES-256-GCM decrypt
    │  input: doc_key_encrypted (stored in users.json)
    ▼
Document key (32 random bytes — in memory only during active session)
    │
    │  AES-256-GCM encrypt/decrypt
    │  nonce: 12 random bytes (unique per write, prepended to ciphertext)
    ▼
Document payload (JSON: {title, body, tags})
```

### 4.2 Key Storage

- **Wrap key:** Never stored. Derived on every login, used once to unwrap the doc key, then discarded.
- **Document key:** Stored in `_session_keys` dict in `services/auth_service.py` (process memory only). Cleared on logout or server restart.
- **doc_key_encrypted (in users.json):** `hex(nonce_12bytes + AES-GCM-ciphertext)` — the doc key wrapped with the wrap key.
- **pbkdf2_salt (in users.json):** `hex(32 random bytes)` — used to derive the wrap key.

### 4.3 Password Change — Key Re-wrap

When a user changes their password, the **doc key is not regenerated**. It is decrypted with the old wrap key and re-encrypted with a new wrap key (derived from the new password + a fresh salt). All documents remain accessible.

```python
# Pseudocode
old_wk = derive_wrap_key(old_password, old_salt)
doc_key = unwrap_key(encrypted_doc_key, old_wk)   # unchanged doc key

new_salt = generate_salt()
new_wk = derive_wrap_key(new_password, new_salt)
new_encrypted_doc_key = wrap_key(doc_key, new_wk)  # re-wrapped
```

---

## 5. Data Architecture

### 5.1 Vault Directory Layout

```
<vault_path>/
└── data/
    ├── documents/
    │   └── {uuid4}.json     # one encrypted file per journal entry
    └── system/
        └── users.json       # user records (encrypted doc keys, bcrypt hashes)
```

### 5.2 Document File Schema (`documents/{id}.json`)

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "owner": "raghav",
  "created_at": "2025-05-09T08:00:00",
  "updated_at": "2025-05-09T08:30:00",
  "payload": "aabbccddeeff..."
}
```

`payload` is a hex string: `nonce(12 bytes) + AES-GCM-ciphertext` of:
```json
{"title": "Morning reflection", "body": "...", "tags": ["personal"]}
```

`id`, `owner`, `created_at`, `updated_at` are stored in plaintext — needed for ownership checks and the startup index without requiring decryption.

### 5.3 Users Schema (`system/users.json`)

```json
{
  "raghav": {
    "username": "raghav",
    "hashed_password": "$2b$12$...",
    "pbkdf2_salt": "aabbcc...",
    "doc_key_encrypted": "ddeeff...",
    "is_root": true
  }
}
```

### 5.4 In-Memory Index

`document_store._index: Dict[str, DocumentFile]` — populated at startup from envelope fields only (no decryption). Contains `id, owner, created_at, updated_at, payload` for all documents.

`document_store.list_documents(username, doc_key)` filters by `owner`, then decrypts each matching document's payload in-memory to extract title/tags for the response.

`auth_service._session_keys: Dict[str, bytes]` — maps username to decrypted doc key. Populated on login, cleared on logout or server restart.

---

## 6. API Contract

Base path: `/api`. All `/documents/*` and `/admin/*` endpoints require `Authorization: Bearer <jwt>`.

### 6.1 Auth — `/api/auth`

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| POST | /login | `{username, password}` | `{access_token, token_type, is_root}` | Sets session key |
| POST | /logout | — | `{status}` | Clears session key |
| GET | /me | — | `{username, is_root}` | |
| PUT | /password | `{old_password, new_password}` | `{status}` | Re-wraps doc key |

### 6.2 Documents — `/api/documents`

| Method | Path | Query | Body | Response |
|---|---|---|---|---|
| GET | / | `search`, `tag` | — | `DocumentMeta[]` |
| GET | /tags | — | — | `string[]` |
| POST | /reload | — | — | `{status}` |
| GET | /{id} | — | — | `Document` |
| POST | / | — | `DocumentCreate` | `Document` (201) |
| PUT | /{id} | — | `DocumentUpdate` | `Document` |
| DELETE | /{id} | — | — | `{status}` |

### 6.3 Admin — `/api/admin` (root only)

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| GET | /users | — | `UserSummary[]` | Lists `{username, is_root}` for all users |
| POST | /users | `{username, password}` | `{status, username}` (201) | Creates non-root account |

### 6.4 Error Codes

| Code | Meaning |
|---|---|
| 401 | Invalid JWT, expired JWT, or session key not found (re-login required) |
| 403 | Root access required |
| 404 | Document not found or not owned by caller |
| 409 | Username already exists |
| 503 | Vault locked or inaccessible |

---

## 7. Authentication & Session Flow

```
Login:
  POST /api/auth/login {username, password}
    → bcrypt.verify(password, hashed_password)
    → derive_wrap_key(password, pbkdf2_salt)
    → unwrap_key(doc_key_encrypted, wrap_key)  → doc_key
    → _session_keys[username] = doc_key
    → jwt.encode({sub: username, is_root: bool, exp: now+8h})
    → return {access_token, is_root}

Document request:
  GET /api/documents/ Bearer <jwt>
    → jwt.decode(token) → username
    → _session_keys.get(username) → doc_key  (401 if missing)
    → list_documents(username, doc_key)

Logout:
  POST /api/auth/logout Bearer <jwt>
    → _session_keys.pop(username)
    → return {status: "logged out"}

Server restart:
  → _session_keys cleared (all users must re-login)
```

---

## 8. Frontend Architecture (`static/app.js`)

### 8.1 State

```javascript
const S = {
  token,      // JWT string | null — persisted in localStorage('helii_token')
  user,       // username string
  isRoot,     // boolean — controls admin link visibility
  docs,       // DocumentMeta[]
  tags,       // string[]
  activeTag,  // string | null
  search,     // string
  selectedId, // string | null
  selectedDoc,// Document | null
  editMode,   // boolean
  editor,     // EasyMDE instance | null
  saveTimer,  // debounce handle (1500ms)
  vaultOk,    // boolean
}
```

### 8.2 Key Flows

**Login:** `doLogin()` → POST /auth/login → store token + `isRoot` → GET /auth/me → `loadDocs()` → `renderApp()`

**Logout:** `logout()` → POST /auth/logout (fire-and-forget) → clear state + localStorage → `renderApp()`

**Session expiry:** `api.req()` receives 401 → calls `logout()` automatically

**Vault recovery:** `retryVault()` → POST /documents/reload → `loadDocs()` → `renderApp()`

**Auto-save:** editor change → `scheduleSave()` → debounce 1500ms → `saveCurrentDoc()` → PUT /documents/{id}

### 8.3 Pending Frontend (Phase 2)

- **Admin page** — user list + create account form (visible when `S.isRoot === true`)
- **Password change UI** — modal accessible from sidebar user area
- Backend for both is fully implemented.

---

## 9. Config Reference

```json
{
  "vault_path": "/Volumes/helii",
  "jwt_secret": "<32-byte hex>",
  "jwt_expire_minutes": 480,
  "app_port": 8000
}
```

`config.json` is gitignored. Rotate `jwt_secret` by generating a new hex string and restarting.

---

## 10. Operational Procedures

### First run
```bash
pip install -r requirements.txt
# Edit config.json with vault_path
python setup.py       # vault must be unlocked
chmod +x start.sh && ./start.sh
```

### Create a new user (root only — API)
```bash
curl -X POST http://localhost:8000/api/admin/users \
  -H "Authorization: Bearer <root-jwt>" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "temp-password"}'
```

### Change password (API)
```bash
curl -X PUT http://localhost:8000/api/auth/password \
  -H "Authorization: Bearer <jwt>" \
  -H "Content-Type: application/json" \
  -d '{"old_password": "current", "new_password": "new"}'
```

### Rotate JWT secret
```bash
python -c "import secrets; print(secrets.token_hex(32))"
# Paste into config.json → jwt_secret → restart
```

### Vault locked mid-session
Click **Retry** in the warning banner. App calls POST /documents/reload, rebuilds the envelope index, resumes normally.

---

## 11. Extension Points

### 11.1 Admin + Password Change UI (Phase 2)
Backend is complete. Frontend needs:
- Admin page component rendered when `S.isRoot === true`
- Calls `api.adminListUsers()` and `api.adminCreateUser()`
- Password change modal calling `api.changePassword(old, new)`

### 11.2 Performance: Metadata Cache
`list_documents()` currently decrypts all owned documents per request. For large vaults, add a per-user metadata cache:
```python
_meta_cache: Dict[str, List[DocumentMeta]] = {}  # username -> cached list
# Invalidate on create/update/delete
```

### 11.3 Document Versioning
On `update_document()`, copy the existing file to `documents/versions/{id}/{updated_at}.json` before overwriting.

### 11.4 Markdown Export (zip)
New `GET /api/documents/export` endpoint: decrypt all user docs, write as `.md` files into a `zipfile.ZipFile` in memory, return `StreamingResponse`.

### 11.5 Multiple Devices
Cryptomator vault synced via Google Drive. Users log in from any device. Session keys are per-process — each device login creates a fresh session.

---

## 12. Security Model

| Boundary | Mechanism |
|---|---|
| Vault at rest | Cryptomator AES-256-GCM (content + filenames encrypted) |
| Document content | App-level AES-256-GCM per user |
| Cross-user isolation | Documents filtered by `owner`; decryption requires user's doc key |
| Root isolation | Root has its own doc key; cannot decrypt other users' documents |
| App access | JWT HS256, bcrypt passwords, localhost binding |
| Session key storage | Process memory only (`_session_keys` dict); never written to disk |
| Password change | Doc key re-wrapped; documents remain accessible; forward secrecy via fresh salt |
| Password forget | Unrecoverable — doc key is derived from password. Root cannot reset. |
| Network | `127.0.0.1` binding only; no LAN/internet exposure |

---

## 13. Known Limitations

| Limitation | Notes |
|---|---|
| v1 data incompatible | v1 documents are unencrypted JSON; v2 expects encrypted payload field |
| Body search reads all docs | Decrypt-then-filter per request; add metadata cache for large vaults (§11.2) |
| Session keys lost on restart | Users must re-login after server restart |
| No password recovery | By design — doc key is derived from password |
| Vendored frontend libraries | Update local copies intentionally when upgrading EasyMDE or marked.js |

---

## 14. Prompt for Coding Assistant

```
You are extending hélii, a locally-hosted encrypted journal.
Read this blueprint fully before writing code.

Key facts:
- FastAPI backend, Python 3.11+
- Documents encrypted with AES-256-GCM before writing to disk
- Per-user doc keys, stored wrapped in vault/data/system/users.json
- Doc keys live in _session_keys (process memory) — populated on login
- All document endpoints receive username from JWT and resolve doc key via get_session_key()
- Root account can create users and list usernames; cannot access other users' documents
- No password reset — only owners can change their own password
- Frontend: vanilla JS, no build step, EasyMDE, S.isRoot controls admin visibility

Implement [DESCRIBE FEATURE HERE] following the existing patterns:
- Use Pydantic V2 (.model_dump)
- FastAPI dependency injection for auth (get_current_user, require_root)
- Pass doc_key from _key() helper in routers to service layer
- Match file/folder structure exactly

[PASTE RELEVANT SECTIONS FROM THIS BLUEPRINT]
```
