#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/setup-secrets.sh
docker compose stop mcp
# Restart the transport even if Apple login fails; DAV/IMAP remain independently usable.
trap 'docker compose up -d mcp' EXIT
docker compose run --rm --no-deps mcp python -m icloud_mcp login
