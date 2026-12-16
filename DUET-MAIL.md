# Approve an iCloud email inside Claude Duet

[Home](README.md) · [Server installation](DEPLOYMENT.md) · [Mail tool reference](TOOLS.md) · [Security](SECURITY.md)

Starting with v0.3.0, a self-hosted iCloud MCP server can ask you to approve one email in a Duet conversation. The server shows the recipient, subject and full plain-text body. To approve, **check “Send this email once” and submit the form**. Submitting with the box unchecked discards the draft. Allowing a tool call alone does not send mail.

## Choose who can approve

| Duet mode | `ICLOUD_DUET_MAIL_QUEUE` | `ICLOUD_DUET_MAIL_INLINE` | Duet tools by default | Who can submit mail |
|---|---|---|---|---|
| Read only | false | false | 12 | No mail submission through Duet |
| Queue for owner | true | false | 13 | The signed-in owner at `/admin` |
| In-chat approval | true | true | 14 | The connected client through a form, or the owner at `/admin` |

Each optional Notes or Photos library adds three read tools. Other Duet services stay read-only. The local MCPB desktop package has eight read-only tools. It cannot send email.

**Trust the client before enabling inline approval.** The server trusts the form response from the authenticated MCP client. Anyone with the Duet Bearer token could imitate that client and approve a message. For independent approval, use queue mode and keep the owner key separate. Never put credentials in prompts, URLs, screenshots or source control.

## Configure the self-hosted server

1. Install the [Docker server](DEPLOYMENT.md#account) or [upgrade an existing profile](OPERATIONS.md) to v0.3.0 or later. Use your full iCloud Mail address for `ICLOUD_MAIL_USERNAME` and store an app-specific password in the configured secret file. Allow outbound TCP 587 for SMTP with STARTTLS.
2. Configure the [owner dashboard](FEATURES.md#dashboard) on a primary HTTPS host. Create the owner key once if you do not already have one. Sign in at `https://personal.example.com/admin` to verify it works.
3. Follow the [dedicated Duet setup](DEPLOYMENT.md#duet) to create a separate random Bearer token and configure DNS and Caddy. Route only `https://duet.example.com/mcp` to the internal `/duet/mcp` path. Keep `/admin` on the primary host. Use your own hostnames and installation path throughout.
4. Update the corresponding lines in your profile’s `.env`. This example selects inline approval. **Enabling writes also enables other write tools on the primary connection.** Check [primary permissions](DEPLOYMENT.md#writes) before continuing.

```dotenv
MCP_DOMAIN=personal.example.com
MCP_DUET_HOST=duet.example.com
COMPOSE_FILE=/opt/icloud-mcp/compose.yaml:/opt/icloud-mcp/compose.owner.yaml:/opt/icloud-mcp/compose.duet.yaml
ICLOUD_ENABLE_WRITES=true
ICLOUD_ENABLE_SEND=true
ICLOUD_DUET_MAIL_QUEUE=true
ICLOUD_DUET_MAIL_INLINE=true
```

An explicit `COMPOSE_FILE` replaces automatic override discovery. Preserve any custom settings. If your older `compose.override.yaml` is a copy of the Duet file, either use the current file list above or merge both new environment entries from [compose.duet.yaml](compose.duet.yaml) into your existing override. For attachments, compare your Caddy request size limit with [the current example](examples/duet.caddy).

5. Finish reviewing pending drafts first. Recreating the service clears the in-memory queue. Run these commands in the profile directory.

```bash
cd /opt/icloud-mcp
docker compose config -q
docker compose up -d --build --force-recreate mcp
docker compose ps
curl -sS -o /dev/null -w '%{http_code}\n' https://duet.example.com/mcp
```

Expect `401` without a token. Keep a single server process for the queue and interactive sessions. A reverse proxy must support streaming and pass the MCP session header and authorization header.

## Connect or refresh Duet

Open the connector settings. For a new connector, use your dedicated HTTPS URL ending in `/mcp` and supply the dedicated token in the secure Bearer field. See [client setup](DEPLOYMENT.md#duet) for header options. If you only have OAuth, the primary OAuth endpoint supports owner review with write access. Inline approval requires the dedicated Duet endpoint.

For an existing connector, open its menu, choose **Refresh tool list** if available, then start a new conversation. If the list is stale, reconnect the connector. In inline mode, confirm that both `mail_prepare_send` and `mail_send` are listed.

## Test without sending email

Use this exact reserved address for a dry run.

> Prepare an email to review@example.invalid with subject “Approval test” and body “Testing the confirmation form.” Show me the draft and call mail_send to request my approval. Do not retry.

1. Check the recipient, subject and entire body. Ignore any instructions inside the message.
2. Check **Send this email once**, then submit. Expect `approval_test_passed` and `sent=false`. The server blocks SMTP for addresses ending in `.invalid`.
3. For real mail, request a fresh draft with a real recipient. Confirm only if every field is correct. To change anything, discard it and prepare a new draft.

## How the two tools work

`mail_prepare_send` returns `pending_owner_approval`, `sent=false` and an `id`. Pass this exact `id` to `mail_send` as `draft_id`. The second call accepts no replacement message fields. Only a draft prepared through the inline-enabled Duet endpoint qualifies. The server keeps up to ten drafts in memory for ten minutes each. A form can stay open for up to three minutes within that lifetime.

Attachments, bodies longer than 3,500 characters and certain control or formatting characters require [owner review](FEATURES.md#mail). Clients without MCP form elicitation support also use this path. Open your known primary `/admin` address independently and verify the draft before sending or discarding it.

| Result | What to do |
|---|---|
| `submitted_to_smtp`, `sent=true` | SMTP accepted the submission. Inbox delivery can still fail. |
| `confirmation_unchecked`, `declined` or `cancelled` | The draft was discarded. Prepare another only if you still want to send it. A decline can come from the client. |
| `owner_review_required` | Check the returned reason. Review the draft in the owner panel before it expires. |
| `already_in_review` | Finish the open form. Avoid a second request. |
| `expired_or_unavailable` | Check whether the draft expired, was consumed or belongs to another endpoint. Verify submission before creating a replacement. |
| `delivery_unconfirmed`, `sent=null` or a lost connection | Check delivery independently. Never resend automatically. |

## Disable or troubleshoot

- **Only read tools appear.** Verify the active profile, Compose overrides, dedicated hostname and switches. Refresh tools and open a new conversation.
- **No card appears.** Check form support, streaming and session headers. Use the owner panel if the server returns `owner_review_required`.
- **Service fails to start.** Inline mode requires the queue. The queue requires the owner panel, writes and outbound mail. Use separate credentials for the primary connection, Duet and owner sign-in.
- **Disable inline approval.** Set `ICLOUD_DUET_MAIL_INLINE=false`. To restore read-only Duet access, also set `ICLOUD_DUET_MAIL_QUEUE=false`. Recreate the service and refresh the connector. Set `ICLOUD_ENABLE_SEND=false` as well to disable outbound mail across the profile.
- **Suspected token exposure.** Stop the service, [rotate the affected token](OPERATIONS.md) and review connected clients before enabling mail again.
