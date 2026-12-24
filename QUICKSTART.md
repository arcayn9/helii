# hélii Quick Start

This guide is for people who want to use hélii from a fresh download.

hélii is a private app that runs on your own computer. Your writing is stored inside a Cryptomator vault, which is like a locked folder. When the vault is locked, hélii cannot read your entries.

## What You Need

- A Windows, Mac, or Linux computer
- Python 3.11 or newer
- Cryptomator
- This hélii app folder

On Windows, install Python from `https://www.python.org/downloads/`. During installation, check **Add python.exe to PATH** if you see that option.

If you are not comfortable with Terminal:

- On Windows, use the `.bat` files.
- On macOS, use the `.command` files.

## Step 1: Install Cryptomator

1. Go to `https://cryptomator.org/downloads/`.
2. Download Cryptomator for your computer.
3. Install and open Cryptomator.

## Step 2: Create Your Vault

1. In Cryptomator, click **Add Vault**.
2. Choose **Create New Vault**.
3. Name it something simple, like `helii`.
4. Choose where to save the vault. Your Documents folder is fine.
5. Create a strong vault password.
6. Unlock the vault.

After unlocking, Cryptomator shows a mounted folder location.

On Windows it may look like:

```text
X:\
```

or:

```text
X:\helii
```

On macOS it often looks like:

```text
/Volumes/helii
```

Keep this path handy. hélii will ask for it during setup.

Important: the Cryptomator password protects the vault itself. hélii also has its own login password.

## Step 3: Get hélii

If you downloaded the project as a zip file:

1. Unzip it.
2. Move the folder somewhere stable, such as `Documents`.
3. Do not move the folder after setup unless you know how to run setup again.

If you use Git:

```bash
git clone <your-repo-url>
cd helii
```

## Step 4: Install the App

### Windows, easiest option

1. Make sure your Cryptomator vault is unlocked.
2. Double-click `install-windows.bat`.
3. If Windows shows a security warning, choose **More info**, then **Run anyway** if you trust this app folder.
4. When asked for the vault path, paste the Cryptomator mounted path, for example:

```text
X:\
```

5. Create the first admin account.

The admin account is the first journal user. It can create other users, but it cannot read their private entries.

### macOS, easiest option

1. Make sure your Cryptomator vault is unlocked.
2. Double-click `install.command`.
3. If macOS blocks it, right-click `install.command`, choose **Open**, then confirm.
4. When asked for the vault path, paste the Cryptomator mounted folder path, for example:

```text
/Volumes/helii
```

5. Create the first admin account.

### Terminal option

Run these commands inside the app folder:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup.py
```

## Step 5: Start hélii

### Windows, easiest option

1. Unlock your Cryptomator vault.
2. Double-click `run-helii-windows.bat`.
3. Your browser should open the journal.

If the browser does not open automatically, go to:

```text
http://localhost:8000
```

### macOS, easiest option

1. Unlock your Cryptomator vault.
2. Double-click `run-helii.command`.
3. Your browser should open the journal.

If the browser does not open automatically, go to:

```text
http://localhost:8000
```

### Terminal option

```bash
./start.sh
```

Then open:

```text
http://localhost:8000
```

## Serving hélii at `/helii/` on the Dell

Once hélii is reachable at `127.0.0.1:8001`, run this command on the Dell.

```bash
sudo tailscale serve --bg --https=443 --set-path=/helii http://127.0.0.1:8001
```

Open `https://<dell-hostname>.<tailnet>.ts.net/helii/`. Opening `/helii` also works. Serve strips the mount path, so FastAPI still receives `/static/…` and `/api/…`. The Mac can keep using `http://localhost:8000/`. [Tailscale Serve reference](https://tailscale.com/docs/reference/tailscale-cli/serve)

For Docker bridge networking, run `uvicorn main:app --host 0.0.0.0 --port 8000` inside the container and publish `127.0.0.1:8001:8000` on the host. Mount `/etc/helii/config.json` read-only at `/app/config.json` and the unlocked journal at `/data/vault`. Set `vault_path` in the mounted config to `/data/vault`.

hélii stores its login token in browser `localStorage`. HTTPS apps on the same hostname and port share that storage across paths, so scripts in a sibling app can read the token. You can keep hélii at `/` on a dedicated HTTPS port for a separate storage origin. [MDN on localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage)

## Daily Use

Each time you want to write:

1. Open Cryptomator.
2. Unlock your journal vault.
3. Start hélii with `run-helii-windows.bat`, `run-helii.command`, or `./start.sh`.
4. Open `http://localhost:8000`.
5. Log in.
6. When finished, stop hélii.
7. Lock the Cryptomator vault.

On Windows or macOS, you can stop hélii by closing the window that opened it.

## Adding Other Users

Only the admin account can create users.

1. Log in as the admin user.
2. Click **Admin**.
3. Create a username and temporary password.
4. Give that password to the person.
5. Ask them to log in and change their password from **Account**.

Important: the admin cannot reset a forgotten password and cannot read another user's entries.

## Changing Your Password

1. Log in.
2. Click **Account**.
3. Choose a new password.

Do not forget this password. If it is lost, the encrypted journal entries for that user cannot be recovered.

## Common Problems

### The app says the vault is locked

Open Cryptomator and unlock the vault. Then click **Retry** in hélii.

### The app cannot find the vault

The vault path in `config.json` is probably wrong, or the vault is not unlocked.

On Windows, the path often looks like:

```text
X:\
```

On macOS, the path usually starts with:

```text
/Volumes/
```

### Double-clicking the install file does nothing

Your operating system may be blocking it.

- On Windows, right-click `install-windows.bat`, choose **Run as administrator** only if normal double-clicking fails. If SmartScreen appears, choose **More info**, then **Run anyway**.
- On macOS, right-click `install.command`, choose **Open**, then confirm.

### The browser says the site cannot be reached

The hélii server is not running. Start it again with `run-helii-windows.bat` on Windows or `run-helii.command` on macOS.

### I forgot my journal password

There is no password reset. This is intentional so that nobody else can unlock your private entries.

If a password is forgotten, that user's entries are permanently inaccessible.

## What Files Matter?

- `install-windows.bat`: first-time setup for Windows
- `run-helii-windows.bat`: starts the app for daily use on Windows
- `install.command`: first-time setup for macOS
- `run-helii.command`: starts the app for daily use on macOS
- `config.json`: local settings, including vault path
- Cryptomator vault: the private encrypted storage

Do not share `config.json` publicly. Do not share your Cryptomator password or journal password.
