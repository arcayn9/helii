# Use Python 3.11 slim image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application
COPY . .

# NOTE: This app is designed for local-only access.
# It requires:
# 1. A Cryptomator vault mounted at the path specified in config.json
# 2. config.json to be present with vault_path, jwt_secret, app_port settings
# 3. setup.py to have been run once to initialize vault structure and root account
# 4. The vault_path must be accessible from the container (mount via -v flag)
#
# Security model: App binds to 127.0.0.1 (localhost only) per design.
# When running in Docker, mount the vault and ensure proper host networking.
#
# Example run command:
#   docker run -v /Volumes/helii:/Volumes/helii \
#     -p 127.0.0.1:8000:8000 \
#     helii

# Port 8000 (configurable via config.json app_port)
EXPOSE 8000

# Start the app binding to localhost (127.0.0.1) only
# The port is read from config.json (default 8000)
CMD ["uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"]