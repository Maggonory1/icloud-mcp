#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p secrets
if [[ -f .env ]] && ! grep -qx "ICLOUD_USERNAME=" .env; then
  echo "Existing .env found. Keep a backup and move it before initial setup." >&2
  exit 1
fi
if [[ -s secrets/icloud_app_password ]]; then
  echo 'Apple credentials already exist. Edit them explicitly to rotate; setup will not overwrite.' >&2
  exit 1
fi
read -r -p 'Apple Account email: ' apple_id
read -r -p 'iCloud Mail login email (Enter = same): ' mail_id
mail_id=${mail_id:-$apple_id}
for address in "$apple_id" "$mail_id"; do
  [[ "$address" =~ ^[a-zA-Z0-9._+%-]+@[a-zA-Z0-9.-]+$ ]] || { echo 'Use a valid email address.' >&2; exit 1; }
done
read -r -s -p 'Apple app-specific password: ' app_password
printf '\n'
[[ -n "$app_password" ]] || { echo 'Password is required.' >&2; exit 1; }
printf '%s' "$app_password" > secrets/icloud_app_password
unset app_password
if [[ ! -s secrets/mcp_token ]]; then
  openssl rand -hex 32 > secrets/mcp_token
fi
printf 'ICLOUD_USERNAME=%s\nICLOUD_MAIL_USERNAME=%s\nMCP_DOMAIN=localhost\nICLOUD_ENABLE_WRITES=false\n' "$apple_id" "$mail_id" > .env
# Compose file-backed secrets preserve host file ownership. Match the image UID.
if [[ $(id -u) -eq 0 ]]; then
  chown 10001:10001 secrets/icloud_app_password secrets/mcp_token
  chmod 0400 secrets/icloud_app_password secrets/mcp_token
else
  sudo chown 10001:10001 secrets/icloud_app_password secrets/mcp_token
  sudo chmod 0400 secrets/icloud_app_password secrets/mcp_token
fi
echo 'Secrets created for container UID 10001. Keep the secrets directory private.'
