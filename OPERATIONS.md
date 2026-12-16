# Maintenance and troubleshooting

[Home](README.md) · [Installation](DEPLOYMENT.md) · [Tool reference](TOOLS.md)

## Check the service

For an [installer profile](FEATURES.md), substitute its directory and port throughout this guide. For example, use `/opt/icloud-mcp-work` and `8766` for a work profile on port 8766. All operations apply to the selected profile only.

```bash
cd /opt/icloud-mcp
docker compose config -q
docker compose ps
curl -fsS http://127.0.0.1:8765/health
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/mcp
docker compose logs --tail=50 mcp
```

Expect `{"status":"ok"}` from `/health` and `401` from `/mcp` without a token. These checks cover the server and its authentication layer. To verify Apple access, call `mail_folders`, `calendar_list`, `contacts_addressbooks`, `drive_list`, and `reminders_lists` individually from your client. Remove addresses, IDs, tokens, and private content before sharing logs.

| Symptom | What to check |
|---|---|
| SSH works in a terminal but MCP fails to start | Test passwordless login with `ssh -T -o BatchMode=yes`. Check Docker permissions and the project path. Make sure SSH startup scripts print nothing extra to stdout. See the [Windows example](DEPLOYMENT.md#ssh) |
| HTTPS returns `401` | Verify the client’s `Authorization: Bearer` header and the token for this endpoint. Duet and the primary endpoint use separate tokens |
| `404` or `421` | Use the external path `/mcp`. Check DNS, the Caddy site, the `Host` header, and `MCP_DOMAIN` or `MCP_DUET_HOST`. The Duet site intentionally returns `404` for `/health` |
| `502` | Check `127.0.0.1:8765/health` on the host. Host Caddy connects to `127.0.0.1:8765`. Compose Caddy connects to `mcp:8000` |
| `Permission denied` | Run `stat -c '%u %a %n' secrets/*`. On a standard installation, expect owner 10001 and mode 400. Keep secrets inaccessible to other users |
| Mail fails while Calendar works | Check `ICLOUD_MAIL_USERNAME` and outbound IMAP connectivity on TCP port 993 |
| Drive or Reminders requests a login | [Renew the web session](DEPLOYMENT.md#web). Verify that Compose still mounts the original project’s `session` volume |
| Only 12 tools appear | Read-only connections expose 12 base tools and up to six additional Notes and Photos tools. Check the feature flags, [write access](DEPLOYMENT.md#writes), and OAuth scope. Reconnect the client |
| The dashboard returns a login error | Verify the HTTPS domain, forwarded Host header, and profile-specific owner key. Sign in again after 15 minutes |
| OAuth returns an invalid callback or target | Check the exact registered redirect and the resource URL including `/mcp`. Choose automatic registration (DCR) and verify the [allowlist](FEATURES.md#oauth) |
| Duet approval card is missing or a draft was discarded | Check the [form requirements, result codes and connector refresh steps](DUET-MAIL.md). A submitted form with the checkbox off discards the draft |
| SMTP delivery is unconfirmed | Verify outbound TCP 587, the full Mail address, and the app-specific password. Check whether the message was delivered before queueing it again |
| `Contact changed` | Retrieve the latest vCard and `etag` with `contacts_get` |
| The connection dropped during a write | Read the item again to see whether the change succeeded. Retrying immediately can create duplicates |

## Rotate passwords and tokens

### App-specific password

Generate a new password through [Apple Account](https://account.apple.com/). Changing or resetting your primary Apple Account password [revokes all existing app-specific passwords](https://support.apple.com/en-us/102654). Run the following on the server.

```bash
cd /opt/icloud-mcp
bash scripts/update-mail-login.sh
```

Press Enter to keep the current mail address. Enter the new app-specific password in four hyphen-separated groups. The script recreates the container. Mail, Calendar, and Contacts share this password. Verify all three services, then revoke the previous app-specific password if it is still active.

### MCP token

The example below rotates the primary token. To rotate the Duet token, change the assignment to `token=secrets/duet_mcp_token`. Run the commands as an administrator and transfer the new value to the affected HTTPS clients through a secure channel. The SSH bridge reads the new token on reconnect.

```bash
cd /opt/icloud-mcp
(
  set -eu
  umask 077
  token=secrets/mcp_token
  test -s "$token"
  tmp=$(mktemp secrets/.rotate.XXXXXX)
  trap 'rm -f -- "$tmp"' EXIT
  openssl rand -hex 32 > "$tmp"
  chmod 0400 "$tmp"
  chown 10001:10001 "$tmp"
  mv -- "$tmp" "$token"
  docker compose up -d --force-recreate --no-deps --wait mcp
)
```

Rotate a leaked token immediately. If you suspect unauthorized access, run `docker compose stop mcp` first to stop incoming requests. If the Apple web session was exposed, revoke web sessions through your Apple Account. Rotating the MCP token alone leaves the Apple session active.

## Back up and update the server

- Save the output of `git rev-parse HEAD` before updating. Keep encrypted backups of `.env`, `secrets/`, `compose.override.yaml`, and your Caddy configuration outside Git.
- You can skip the session backup and sign in again after restoring. To preserve the session, stop `mcp` before backing up the `session` volume and protect the backup as a secret. Avoid `docker compose down -v` during routine updates because it removes volumes.
- Review incoming changes. Compare your local `compose.override.yaml` with the updated `compose.duet.yaml` before applying any Duet configuration changes.

```bash
cd /opt/icloud-mcp
git status --short
git fetch origin
git diff --stat HEAD..origin/main
git merge --ff-only origin/main
docker compose config -q
docker compose up -d --build --wait mcp
curl -fsS http://127.0.0.1:8765/health
```

If the Compose Caddy configuration changed, apply it with `docker compose --profile public up -d --force-recreate --no-deps caddy`.

To roll back, check that your working tree is clean. Run `git switch --detach <saved-commit>` with the commit ID you saved, then rebuild the service with `docker compose up -d --build --wait mcp`. To return to the main branch, run `git switch main` and rebuild again.

## Stop or retire the service

Run `docker compose stop mcp` to pause the service and `docker compose up -d --wait mcp` to start it again. To retire the connection, disconnect OAuth clients in the dashboard before stopping the profile. Remove the MCP entry from each client, remove its Caddy site, and revoke the app-specific password and web session. Check whether other services rely on the same credentials before revoking them.

## Run the tests

Use Python 3.12 or later. The Docker image uses Python 3.13. Run the following commands from the project directory.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
```

The tests use synthetic data and a simulated SMTP transport. They also exercise OAuth consent, PKCE, refresh rotation, revocation, profile isolation, dashboard access, and outbound mail approval. They cover MCP authentication, separation of the Duet and primary connections, write permissions, read-only IMAP behavior, contacts, Drive paths, timestamps, and redaction of provider errors. Verify access to a live Apple Account separately.
