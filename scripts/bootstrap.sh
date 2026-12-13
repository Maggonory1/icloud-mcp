#!/usr/bin/env bash
# Start the transport before the account owner enters Apple credentials.
set -euo pipefail
[[ $(id -u) -eq 0 ]] || { echo 'Run bootstrap as root.' >&2; exit 1; }
cd "$(dirname "$0")/.."
umask 077
mkdir -p secrets
if [[ ! -e .env ]]; then
  printf 'ICLOUD_USERNAME=\nICLOUD_MAIL_USERNAME=\nMCP_DOMAIN=localhost\nICLOUD_ENABLE_WRITES=false\n' > .env
fi
if [[ ! -e secrets/icloud_app_password ]]; then
  : > secrets/icloud_app_password
fi
if [[ ! -s secrets/mcp_token ]]; then
  openssl rand -hex 32 > secrets/mcp_token
fi
chown 10001:10001 secrets/icloud_app_password secrets/mcp_token
chmod 0400 secrets/icloud_app_password secrets/mcp_token
docker compose up -d --build mcp
