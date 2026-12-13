#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(id -u) == 0 && -s secrets/mcp_token ]] || { echo "Run as administrator after account setup." >&2; exit 1; }
umask 077
set -o noclobber
openssl rand -hex 32 > secrets/owner_key
chown 10001:10001 secrets/owner_key
chmod 0400 secrets/owner_key
echo "Keep secrets/owner_key private. Use this key only on the HTTPS owner page."
