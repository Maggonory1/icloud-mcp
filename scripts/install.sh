#!/usr/bin/env bash
# One fresh Compose project per Apple Account. Never replace an existing deployment.
set -euo pipefail
umask 077
profile=${1:-personal}
port=${2:-8765}
domain=${3:-localhost}
[[ $profile =~ ^[a-z][a-z0-9-]{0,30}$ ]] || { echo "Invalid profile name." >&2; exit 2; }
[[ $port =~ ^[1-9][0-9]{3,4}$ ]] && ((port >= 1024 && port <= 65535)) || { echo "Invalid port." >&2; exit 2; }
[[ $domain == localhost || $domain =~ ^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$ ]] || { echo "Invalid domain." >&2; exit 2; }
[[ $(id -u) == 0 ]] || { echo "Run as a Linux administrator." >&2; exit 1; }
for cmd in git docker openssl curl; do command -v "$cmd" >/dev/null; done
docker compose version
docker info >/dev/null
project="icloud-mcp-$profile"
target="/opt/$project"
if [[ -e $target || -L $target ]] || docker volume inspect "${project}_session" >/dev/null 2>&1; then
  echo "Profile already exists. Use another name or follow OPERATIONS.md." >&2
  exit 1
fi
if (echo >/dev/tcp/127.0.0.1/"$port") 2>/dev/null; then
  echo "Choose another loopback port." >&2
  exit 1
fi
# Clone only tracked project files. Never copy another account's local configuration.
source_dir=$(cd "$(dirname "$0")/.." && pwd)
git clone --no-local --no-hardlinks "$source_dir" "$target"
cd "$target"
git remote set-url origin https://github.com/Maggonory1/icloud-mcp.git
unset COMPOSE_PROJECT_NAME COMPOSE_FILE MCP_PORT MCP_DOMAIN ICLOUD_USERNAME ICLOUD_MAIL_USERNAME
unset ICLOUD_ENABLE_WRITES ICLOUD_ENABLE_NOTES ICLOUD_ENABLE_PHOTOS ICLOUD_ENABLE_SEND MCP_OAUTH_CALLBACKS
bash scripts/setup-secrets.sh
sed -i "s/^MCP_DOMAIN=.*/MCP_DOMAIN=$domain/" .env
printf 'COMPOSE_PROJECT_NAME=%s\nMCP_PORT=%s\n' "$project" "$port" >> .env
if [[ $domain != localhost ]]; then
  bash scripts/owner-key.sh
  printf 'COMPOSE_FILE=%s/compose.yaml:%s/compose.owner.yaml\n' "$target" "$target" >> .env
fi
read -r -p "Connect Drive, Reminders, Notes and Photos now? [y/N] " use_web
if [[ $use_web =~ ^[Yy]$ ]]; then
  printf 'ICLOUD_ENABLE_NOTES=true\nICLOUD_ENABLE_PHOTOS=true\n' >> .env
fi
docker compose config -q
docker compose build mcp
if [[ $use_web =~ ^[Yy]$ ]]; then
  docker compose run --rm --no-deps mcp python -m icloud_mcp login ||
    echo "Web login incomplete. Retry using DEPLOYMENT.md." >&2
fi
docker compose up -d --wait mcp
curl -fsS "http://127.0.0.1:$port/health"
printf '\nInstalled %s in %s\n' "$profile" "$target"
printf 'SSH bridge command on server: docker compose --project-directory %s exec -T mcp python -m icloud_mcp.bridge\n' "$target"
if [[ $domain != localhost ]]; then
  printf 'Configure HTTPS before opening https://%s/admin. See FEATURES.md.\n' "$domain"
fi
