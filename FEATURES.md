# Installation profiles and optional features

[Home](README.md) · [Manual setup](DEPLOYMENT.md) · [Tool reference](TOOLS.md) · [Operations](OPERATIONS.md)

[Multiple accounts](#profiles) · [Notes and Photos](#libraries) · [Owner dashboard](#dashboard) · [OAuth](#oauth) · [Outbound mail](#mail)

<a id="profiles"></a>
## Install one or more accounts

Each profile has its own checkout, Docker Compose project, session volume, secrets, server process, and loopback port. Add a separate MCP entry for each account. This lets you use multiple accounts in the same client without giving a single MCP token access to all of them. An administrator with access to Docker on the host can control every profile.

Use a Linux administrator shell with Docker Engine, Compose v2, Bash, Git, curl, and OpenSSL. Review [the installer](scripts/install.sh) before running it. From a directory without an existing `icloud-mcp-installer` checkout, run the following command.

```bash
git clone https://github.com/Maggonory1/icloud-mcp.git icloud-mcp-installer && bash icloud-mcp-installer/scripts/install.sh personal 8765
```

Enter the two email addresses and an [Apple app-specific password](https://support.apple.com/en-us/102654) when prompted. The installer asks whether to connect the web services. Answering yes enables Notes and Photos, then starts the interactive web login for those services, Drive, and Reminders. Writes remain disabled. The installer builds the image and checks the local service. It never installs Docker, opens firewall ports, or configures DNS.

Install a second account using a different profile name and port. The optional third argument sets a dedicated HTTPS hostname and generates an owner key for that profile. Replace the example domain before running the command.

```bash
bash icloud-mcp-installer/scripts/install.sh work 8766 work.example.com
```

| Profile | Installation directory | Loopback port | Suggested MCP name |
|---|---|---|---|
| personal | `/opt/icloud-mcp-personal` | 8765 | `icloud-personal` |
| work | `/opt/icloud-mcp-work` | 8766 | `icloud-work` |

The installer refuses to overwrite an existing directory or account volume. If a setup step fails, inspect the new profile directory and resume the relevant step from [manual setup](DEPLOYMENT.md). To update a profile, follow [Operations](OPERATIONS.md) from that directory. A previous manual installation in `/opt/icloud-mcp` can keep using its original port and volume.

On your computer, configure separate SSH entries. Replace the example SSH account and host. For Claude Code, replace `codex mcp add` with `claude mcp add --scope user --transport stdio` in each command.

```bash
codex mcp add icloud-personal -- ssh -T -o BatchMode=yes user@server.example.com docker compose --project-directory /opt/icloud-mcp-personal exec -T mcp python -m icloud_mcp.bridge
codex mcp add icloud-work -- ssh -T -o BatchMode=yes user@server.example.com docker compose --project-directory /opt/icloud-mcp-work exec -T mcp python -m icloud_mcp.bridge
```

Identify the intended profile in each prompt. An AI client with access to both profiles can read data from both. For stronger separation use separate client configurations.

<a id="libraries"></a>
## Enable Notes and Photos

In the selected profile directory, edit the existing `.env` values or add them once. Each feature can be enabled independently.

```dotenv
ICLOUD_ENABLE_NOTES=true
ICLOUD_ENABLE_PHOTOS=true
```

Follow the [interactive web login](DEPLOYMENT.md#web) if this profile has no trusted session. After changing any settings in this guide, run these commands from that profile’s directory and reconnect your client.

```bash
docker compose config -q
docker compose up -d --build --force-recreate --no-deps --wait mcp
```

Try `notes_folders`, `notes_list`, `photos_albums`, and `photos_list` first. [Tool examples](TOOLS.md) cover reading a note, fetching a photo version, creating a note, and creating an album. Creation requires `ICLOUD_ENABLE_WRITES=true`, which also enables the other write tools. Existing read tokens, including Duet tokens, can access each newly enabled library.

These tools use [pyicloud](https://github.com/timlaing/pyicloud) and depend on Apple web access. Locked note contents, note attachments, photo uploads, and photo deletion are unavailable. A photo version must have a known size of at most 1 MB. A full-resolution original may exceed that limit.

<a id="dashboard"></a>
## Secure the web dashboard

The owner dashboard is optional. It displays the current account and tool set, lets the owner disconnect OAuth clients, and presents queued email for review. Each profile has its own dashboard and credentials.

If you supplied a domain to the installer, skip key generation and use the profile’s existing `COMPOSE_FILE`. For a manual installation or SSH-only profile, run the key helper once as an administrator.

```bash
cd /opt/icloud-mcp-personal
bash scripts/owner-key.sh
```

Set the following in that profile’s `.env`. Use your actual directory and domain. Absolute paths let Compose find the same files when the SSH bridge starts from another directory.

```dotenv
MCP_DOMAIN=personal.example.com
COMPOSE_FILE=/opt/icloud-mcp-personal/compose.yaml:/opt/icloud-mcp-personal/compose.owner.yaml
```

If you already have a `compose.override.yaml` for Duet or another service, append its absolute path with a colon to `COMPOSE_FILE`. An explicit file list replaces automatic override discovery. Keep the dedicated Duet site and token separate.

Configure DNS and HTTPS. When multiple profiles share a host, run a single Caddy instance on the host, with a site block for each profile. Here is an example for two profiles with the dashboard enabled on both. Forward the entire site so discovery, authorization, and the dashboard are available.

```caddyfile
personal.example.com {
    request_body {
        max_size 2MB
    }
    reverse_proxy 127.0.0.1:8765
}
work.example.com {
    request_body {
        max_size 2MB
    }
    reverse_proxy 127.0.0.1:8766
}
```

Preserve the original Host header. Validate and reload the host Caddy configuration. For a single profile you can instead use [the bundled public profile](DEPLOYMENT.md#https) when ports 80 and 443 are free. Never publish the raw container port.

Recreate the service using the commands above. Open `https://personal.example.com/admin` on the correct domain. Transfer the contents of `secrets/owner_key` through a trusted password manager. Enter that key only in the owner sign-in form. Never enter an Apple password or an MCP token there. The session cookie requires HTTPS and expires after 15 minutes. Sign out when finished.

The owner key is separate from MCP access tokens and protects the local OAuth database. Keep an encrypted backup. To rotate a compromised key, stop the profile, securely move the old key out of `secrets/`, run `bash scripts/owner-key.sh` again, and recreate the container. Reconnect OAuth clients. Rotate any exposed static tokens separately.

<a id="oauth"></a>
## Connect an OAuth 2.1 client

Enable the owner dashboard first. Add exact, comma-separated callback URLs to `.env`. For Claude, use the callback in [Claude’s connector guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

```dotenv
MCP_OAUTH_CALLBACKS=https://claude.ai/api/mcp/auth_callback
```

Recreate the service. An empty allowlist disables OAuth while leaving the dashboard available. Use trusted HTTPS callbacks or exact loopback URLs for local clients. Wildcards are unsupported.

1. Open the client’s remote MCP connector settings and enter `https://personal.example.com/mcp` with your own domain.
2. Choose **OAuth** and **Automatic registration (DCR)** where offered. This server supports dynamic client registration. It does not implement client ID metadata documents.
3. Sign in on your own dashboard. Check the account, callback, client ID, and requested permissions. The client name is supplied by the requester. Approve only a connection you initiated.
4. Test a read tool such as `mail_folders`. To remove access, open `/admin` and choose **Disconnect** for that client.

The [MCP authorization flow](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization) uses authorization codes with PKCE S256. Clients receive `icloud.read` by default. Clients requesting `icloud.write` also need writes enabled on the server and explicit owner consent. Write scope includes read access and can permit deletion. It cannot bypass the SMTP approval step.

Authorization requests expire after 5 minutes. Codes are single-use and expire after 90 seconds. Access tokens last 15 minutes. Each refresh replaces the previous token pair and issues a new 30-day refresh token. Reusing an old refresh token revokes the token family. The SDK exposes `/register`, `/authorize`, `/token`, and `/revoke`. Check discovery without credentials.

```bash
curl -fsS https://personal.example.com/.well-known/oauth-protected-resource/mcp
curl -fsS https://personal.example.com/.well-known/oauth-authorization-server
```

Existing static Bearer tokens continue to work. Disconnecting an OAuth client does not invalidate a separate static token. The dedicated Duet hostname uses its dedicated token. Use the primary hostname for OAuth.

<a id="mail"></a>
## Send an email with attachments

For [Claude Duet in-chat approval](DUET-MAIL.md), enable the queue and inline switches after setting up the owner dashboard. Attachments always require dashboard review.

Enable the dashboard first. The following two switches enable general writes and the outbound queue for this profile. Review the other [write permissions](DEPLOYMENT.md#writes) before enabling them.

```dotenv
ICLOUD_ENABLE_WRITES=true
ICLOUD_ENABLE_SEND=true
```

Recreate the service and reconnect the MCP client. Use the full iCloud Mail email address as `ICLOUD_MAIL_USERNAME`. Allow outbound TCP 587 for [Apple’s SMTP service](https://support.apple.com/en-gb/102525). The server uses STARTTLS with certificate verification and the existing app-specific password.

1. Ask the client to prepare a message with `mail_prepare_send`. See the [attachment example](TOOLS.md).
2. Open `/admin` independently. Check the sender, recipient, subject, and entire body. Review each attachment’s name, size, and SHA-256 digest. Download only files you trust.
3. Choose **Approve and send** to submit the exact queued message or **Discard** to reject it. SMTP acceptance does not guarantee delivery.

The queue holds at most ten messages in memory. Messages expire after ten minutes and disappear on restart. Approval consumes the entry before SMTP submission. If the connection fails, check delivery before preparing another copy. No background retry runs. To disable outbound email, turn off both Duet mail switches, set `ICLOUD_ENABLE_SEND=false` and recreate the service.
