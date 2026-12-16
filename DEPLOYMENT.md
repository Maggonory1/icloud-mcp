# Installation and client setup

[Home](README.md) · [Tool reference](TOOLS.md) · [Troubleshooting](OPERATIONS.md)

[Optional features and multiple accounts](FEATURES.md) · [Account setup](#account) · [Drive and Reminders](#web) · [SSH](#ssh) · [Duet](#duet) · [Primary HTTPS endpoint](#https) · [Write access](#writes)

<a id="account"></a>
## 1. Prepare the server and Apple Account

Install [Docker Engine and Compose](https://docs.docker.com/engine/install/), Git, Bash, OpenSSL, and curl. These instructions assume a standard Linux Docker installation and administrator privileges. If you use rootless Docker or UID remapping, adjust file ownership for your environment. Apple services require outbound HTTPS and IMAP over TLS on TCP ports 443 and 993. Keep inbound ports 8765 and 8000 closed.

If you already installed the server, skip initial setup. The manual examples use `/opt/icloud-mcp` and port `8765`. Substitute your profile directory and port if you used the [installer](FEATURES.md). For a new installation, run the following on the server.

```bash
docker compose version
git clone https://github.com/Maggonory1/icloud-mcp.git /opt/icloud-mcp
cd /opt/icloud-mcp
bash scripts/setup-secrets.sh
```

The setup script creates `.env`. Use `.env.example` as a reference. You do not need to copy it before setup.

| Terminal prompt | What to enter |
|---|---|
| Apple Account email | The email address you use to sign in to your Apple Account |
| iCloud Mail login email | Your iCloud Mail address. Press Enter if it matches the first address |
| Apple app-specific password | The password generated at [Apple Account](https://account.apple.com/) under **Sign-In and Security → App-Specific Passwords** |

[Apple requires two-factor authentication](https://support.apple.com/en-us/102654) to generate an app-specific password. The terminal hides the characters as you type.

The script saves the app-specific password in `secrets/icloud_app_password` and generates a random token in `secrets/mcp_token`. The container reads these files as UID 10001. Keep both values out of chat messages.

```bash
docker compose up -d --build --wait mcp
docker compose ps
curl -fsS http://127.0.0.1:8765/health
```

A response of `{"status":"ok"}` confirms that the MCP process is running. After connecting a client, call `mail_folders`, `calendar_list`, and `contacts_addressbooks` separately to verify Apple access. Each service can be tested independently.

**If the account owner will sign in later**, an administrator can run `bash scripts/bootstrap.sh` on a fresh installation to start the server without Apple credentials. The account owner can then run `bash scripts/connect-account.sh` once from the project directory. It combines initial credential setup with the web login below. For an existing installation, follow the [credential rotation instructions](OPERATIONS.md).

<a id="web"></a>
## 2. Sign in for Drive, Reminders, Notes, and Photos

Use an interactive terminal on a trusted server. The service stops briefly so only one process can write to the session. The exit trap restarts the service even if login fails.

```bash
cd /opt/icloud-mcp
(
  set -e
  docker compose stop mcp
  trap 'docker compose up -d mcp' EXIT
  docker compose run --rm --no-deps mcp python -m icloud_mcp login
)
```

1. Enter your primary Apple Account password only at the `Apple Account password` prompt. Keep it out of `.env` and client configuration files.
2. If Apple asks for verification, review the request on your trusted device and enter the verification code in the terminal.
3. After `Login saved` appears, test `drive_list` and `reminders_lists` from your client. Repeat this section when the session expires.

The Docker volume named `session` stores session data and cookies under `/data` inside the container. Run a single MCP server replica. The login helper cannot handle hardware security keys or legacy two-step authentication. Mail, Calendar, and Contacts can still be used without the web login.

<a id="ssh"></a>
## 3. Connect from a computer over SSH

`Codex or Claude Code → SSH stdio → icloud_mcp.bridge → http://127.0.0.1:8000/mcp`

The last address is inside the container. On the Linux host, the service listens on `127.0.0.1:8765`. The bridge reads the token on the server. Use a trusted SSH account with key-based authentication and Docker access. Docker control grants extensive privileges on the host.

Verify the server’s SSH host key fingerprint against a trusted source. Replace `user@server.example.com` and adjust the project path if necessary. Run these commands on your computer.

```bash
ssh user@server.example.com
# Once connected, return to the local shell
exit
ssh -T -o BatchMode=yes user@server.example.com docker compose --project-directory /opt/icloud-mcp ps
```

The final command should list the `mcp` service without prompting for a password. Run the [registration command for your client](README.md) on your computer. Check the result with `codex mcp list` or `claude mcp list`. Give SSH and HTTPS configurations different names if you use both.

If Windows OpenSSH only fails when launched by Codex, add the following line to the existing `[mcp_servers.icloud]` section of your Codex configuration. Adjust the paths to match your system.

```toml
env = { PROGRAMDATA = 'C:\ProgramData', PROGRAMFILES = 'C:\Program Files', COMSPEC = 'C:\Windows\System32\cmd.exe' }
```

<a id="duet"></a>
## 4. Set up a dedicated read-only HTTPS endpoint for Claude Duet

The primary connection can continue to use SSH. Caddy runs on the host and serves a dedicated subdomain for remote clients. The Duet endpoint has its own token and starts with read tools only (12 by default, up to 18). For optional mail approval, complete the [Duet mail guide](DUET-MAIL.md) using a separate owner hostname. If `COMPOSE_FILE` is set for the owner panel, follow the [combined configuration](FEATURES.md#dashboard) before enabling Duet. Keep the primary token separate.

1. Choose a subdomain to replace `duet.example.com`. Point its DNS A record at the server. If you publish an AAAA record, verify IPv6 connectivity too. Allow Caddy to receive traffic on ports 80 and 443 for [automatic HTTPS](https://caddyserver.com/docs/automatic-https).
2. Add `MCP_DUET_HOST=duet.example.com` to `/opt/icloud-mcp/.env` using your actual hostname. Omit `https://` and `/mcp`. Keep `MCP_DOMAIN=localhost` for the primary SSH connection.
3. Run the following commands as an administrator. If `compose.override.yaml` already exists, merge the [Duet settings](compose.duet.yaml) into it manually. The `cp -n` command preserves an existing file.

```bash
cd /opt/icloud-mcp
umask 077
if [ ! -s secrets/duet_mcp_token ]; then
  openssl rand -hex 32 > secrets/duet_mcp_token
fi
chown 10001:10001 secrets/duet_mcp_token
chmod 0400 secrets/duet_mcp_token
cp -n compose.duet.yaml compose.override.yaml
docker compose config -q
docker compose up -d --wait mcp
```

4. Add the site block from [examples/duet.caddy](examples/duet.caddy) to `/etc/caddy/Caddyfile` on the host. Replace the hostname on the first line with the value of `MCP_DUET_HOST`. Preserve any other site configurations. If Caddy runs as a system service, validate and reload it. Replace the example domain in the test command.

```bash
caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
curl -sS -o /dev/null -w '%{http_code}\n' https://duet.example.com/mcp
```

An unauthenticated request should return `401`. The external path is `/mcp`. Caddy forwards only this path to `/duet/mcp` internally and returns `404` for other paths. Leave the Compose `public` profile disabled when using this setup.

5. Open the custom connector dialog in Claude. Set the name to `iCloud Read Only` and the URL to `https://duet.example.com/mcp` with your own domain. If the dialog offers **API key → Authorization Bearer**, enter only the value of `secrets/duet_mcp_token` in the secure field. If it provides custom headers instead, set `Authorization` to `Bearer <token>`. Use a trusted password manager to transfer the token.
6. Enable the connector in a new conversation and ask, “Show the subjects of my five most recent iCloud emails.” Drive and Reminders also require the web login in section 2.

For an OAuth client, use the [primary endpoint with OAuth enabled](FEATURES.md#oauth). The dedicated Duet endpoint uses a static Bearer token. Never put a token in the URL.

<a id="https"></a>
## 5. Expose the primary HTTPS endpoint if needed

Choose this option if a client needs the primary tool set over HTTPS. Dockerized Caddy needs ports 80 and 443 available on the host. Configure DNS and replace `MCP_DOMAIN=icloud-mcp.example.com` in `.env` with your own domain. Update the example URL below as well.

```bash
cd /opt/icloud-mcp
docker compose --profile public up -d --build --wait
curl -fsS https://icloud-mcp.example.com/health
```

On the client computer, set `ICLOUD_MCP_TOKEN` to the value of `secrets/mcp_token`. In Bash, use the following commands to enter it for the current terminal without placing the value in command history.

```bash
read -rsp 'MCP token: ' ICLOUD_MCP_TOKEN
echo
export ICLOUD_MCP_TOKEN
```

- **Codex** — Merge the [TOML example](examples/codex-config.toml) into `~/.codex/config.toml`. See the [Codex MCP documentation](https://developers.openai.com/codex/mcp/).
- **Claude Code** — Merge the [JSON example](examples/claude-mcp.json) into `.mcp.json` in a trusted project. Leave `${ICLOUD_MCP_TOKEN}` as a variable. See the [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp).

Replace the example domain and start your client from the same terminal. Keep literal tokens out of configuration files. If you adapt these examples for the read-only Duet endpoint, use its dedicated domain and token.

<a id="writes"></a>
## 6. Enable or disable writes

Set `ICLOUD_ENABLE_WRITES=true` in `.env` to enable writes. To disable writes, set both `ICLOUD_ENABLE_SEND=false` and `ICLOUD_ENABLE_WRITES=false`. Recreate the service after either change.

```bash
docker compose up -d --force-recreate --no-deps --wait mcp
```

Reconnect your client. With writes enabled and optional features off, the primary connection exposes 23 tools and Duet exposes 12. Write access applies to Calendar, Contacts, Drive, Reminders, and any enabled Notes or Photos tools together. [Outbound mail](FEATURES.md#mail) requires an additional flag and owner review. A trusted Duet client can also use [opt-in form approval](DUET-MAIL.md). Verify the target before modifying important data. Start with a dedicated test list or folder.
