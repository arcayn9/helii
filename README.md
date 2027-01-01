# hélii

A locally-hosted private journal with double-layer encryption: Cryptomator encrypts the vault at rest, and the app applies AES-256-GCM encryption to every document before writing it to disk.

## Start here

If you are setting this up for the first time, especially without much terminal experience, read:

**[QUICKSTART.md](QUICKSTART.md)**

For macOS users, the app includes:

- `install.command` — double-click first-time installer
- `run-helii.command` — double-click daily launcher

For Windows users, the app includes:

- `install-windows.bat` — double-click first-time installer
- `run-helii-windows.bat` — double-click daily launcher

## Stack
- **Backend:** Python + FastAPI
- **Document encryption:** AES-256-GCM (per-user key, derived from password via PBKDF2)
- **Storage:** Encrypted JSON documents inside a Cryptomator vault
- **Auth:** JWT HS256 + bcrypt, credentials stored inside vault
- **Frontend:** Vanilla JS + EasyMDE (Markdown editor)

## Encryption model

Each user has a unique **document key** (AES-256, random) generated at account creation. This key is stored encrypted in `system/users.json`, wrapped by a key derived from the user's password using PBKDF2-HMAC-SHA256 (600,000 iterations).

On login, the document key is decrypted in memory and used for all read/write operations during the session. It is never written to disk in plaintext.

```
User password
    │  PBKDF2-HMAC-SHA256 (600k iterations + per-user salt)
    ▼
Wrap key  ──decrypt──►  Document key (in memory only)
                              │
                              ▼  AES-256-GCM
                        Document payload (title + body + tags)
```

**Result:** Even if someone extracts files from the vault, documents are unreadable without the user's password.

## Account model

- **Root account:** Created during `setup.py`. Can create new accounts and view the user list. Cannot access other users' documents.
- **Regular accounts:** Created by root. Can only access their own documents.
- **Password changes:** Each user can change their own password only. The document key is re-wrapped transparently — existing data remains accessible.
- **No password reset:** Root cannot reset another user's password. If a password is forgotten, that user's documents are permanently inaccessible (they are encrypted with the user's key).

## Requirements
- Python 3.11+
- Cryptomator vault mounted and accessible
- Windows / macOS / Linux

## Setup

For a simpler, step-by-step setup including Cryptomator, use [QUICKSTART.md](QUICKSTART.md).

### Windows helper setup

Unlock your Cryptomator vault, then double-click:

```text
install-windows.bat
```

To start the app later, double-click:

```text
run-helii-windows.bat
```

If Windows shows a security warning, choose **More info**, then **Run anyway** if you trust this app folder.

### macOS helper setup

Unlock your Cryptomator vault, then double-click:

```text
install.command
```

To start the app later, double-click:

```text
run-helii.command
```

If macOS blocks either file, right-click it, choose **Open**, then confirm.

### Manual setup

### 1. Install dependencies
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 2. Configure vault path
If `config.json` does not exist yet, copy the example file:

```bash
cp config.example.json config.json
```

Then edit `config.json`:

```json
{
  "vault_path": "/Volumes/helii"
}
```

On Windows, your vault path may look like `X:\`.

### 3. Run first-time setup
Unlock your vault in Cryptomator, then:
```bash
.venv/bin/python setup.py
```
Creates vault directory structure and the root account.

### 4. Start the app
```bash
chmod +x start.sh
./start.sh
```

Open **http://localhost:8000**

## Daily workflow
```
Unlock vault in Cryptomator
  → ./start.sh
  → http://localhost:8000  →  log in
  → Use hélii
  → Ctrl+C (stop server)
  → Lock vault in Cryptomator
```

On phones, hélii opens to the entry list with search and **New entry**. Open an entry to read it full-width, or tap **Edit** to write. **Entries** returns to the list, **Preview** shows rendered Markdown, and **Save & lock** returns to read-only mode. If a save fails, keep the editor open and use **Retry save**. The unsaved draft lives in the open page.

## Managing accounts (root only)

From the admin page (visible to root only after login):
- View all registered usernames
- Create a new account with a username and temporary password
- Share the temporary password with the user; they should change it on first login

## Changing your password

Use the password change option from **Account** in the app. Or via API:
```bash
curl -X PUT http://localhost:8000/api/auth/password \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"old_password": "current", "new_password": "new-password"}'
```

## Updating the JWT secret

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```
Paste into `config.json` → `jwt_secret`. Restart the server. All existing sessions are immediately invalidated.

## Vault directory structure
```
<vault>/
  data/
    documents/   ← encrypted journal entries ({uuid}.json)
    system/      ← users.json (bcrypt hashes + encrypted doc keys)
```

## Security notes
- `config.json` is gitignored — never commit it
- JWT secret is auto-generated during setup
- App binds to `127.0.0.1` only — not accessible on your network
- Locking the vault makes all content inaccessible to the app
- Document keys never touch disk in plaintext — in-memory only during active session
- **Migration:** v1 data (unencrypted) is incompatible with v2. Start with a fresh vault.

## Known limitations
- Body search decrypts all user documents per request — acceptable at personal journal scale
