#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env && -d secrets ]] || { echo 'Run the account setup first.' >&2; exit 1; }
umask 077

read -r -p 'iCloud Mail address (Enter to keep current): ' mail_address
if [[ -n "$mail_address" && ! "$mail_address" =~ ^[a-zA-Z0-9._+%-]+@[a-zA-Z0-9.-]+$ ]]; then
  echo 'Enter a valid email address.' >&2
  exit 1
fi
read -r -s -p 'Apple app-specific password: ' app_password
printf '\n'
if [[ ! "$app_password" =~ ^[a-zA-Z0-9]{4}(-[a-zA-Z0-9]{4}){3}$ ]]; then
  echo 'Enter the generated app-specific password as xxxx-xxxx-xxxx-xxxx.' >&2
  exit 1
fi

password_file=$(mktemp secrets/.icloud_app_password.XXXXXX)
config_file=''
cleanup() {
  rm -f -- "$password_file"
  if [[ -n "$config_file" ]]; then
    rm -f -- "$config_file"
  fi
}
trap cleanup EXIT
printf '%s' "$app_password" > "$password_file"
unset app_password
chmod 0400 "$password_file"
if [[ $(id -u) -eq 0 ]]; then
  chown 10001:10001 "$password_file"
else
  sudo chown 10001:10001 "$password_file"
fi
if [[ -n "$mail_address" ]]; then
  config_file=$(mktemp .env.XXXXXX)
  awk '!/^ICLOUD_MAIL_USERNAME=/' .env > "$config_file"
  printf 'ICLOUD_MAIL_USERNAME=%s\n' "$mail_address" >> "$config_file"
  mv -- "$config_file" .env
fi
mv -- "$password_file" secrets/icloud_app_password
docker compose up -d --force-recreate --no-deps mcp
