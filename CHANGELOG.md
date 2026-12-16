# Changelog

## Unreleased

## [0.3.0](https://github.com/Maggonory1/icloud-mcp/releases/tag/v0.3.0) — 2026-12-16

### Approve email in Claude Duet

This release adds optional in-chat approval to the self-hosted server. Duet remains read-only until you enable mail. Choose dashboard review or let a trusted client request one-time approval for a short plain-text message.

- Review the full draft, check **Send this email once** and submit. An unchecked box, cancellation or decline discards the draft.
- Attachments, long messages and clients without form support use the owner dashboard.
- Try the confirmation flow with `review@example.invalid` without contacting SMTP.
- The desktop MCPB bundle continues to expose eight read-only tools.

**Before enabling inline approval**, protect the Duet token like a sending credential. The server trusts the authenticated client's form response. Keep inline approval off if you need independent owner sign-in.

Follow the [English setup and troubleshooting guide](https://github.com/Maggonory1/icloud-mcp/blob/v0.3.0/DUET-MAIL.md) to upgrade Compose, refresh the connector and test safely. See [all 33 tools](https://github.com/Maggonory1/icloud-mcp/blob/v0.3.0/TOOLS.md) and [desktop installation](https://github.com/Maggonory1/icloud-mcp/blob/v0.3.0/REGISTRY.md).

## [0.2.1](https://github.com/Maggonory1/icloud-mcp/releases/tag/v0.2.1) — 2026-12-14

### What changed

- All 32 server tools now describe when to use them, what they return, and how to choose inputs. The local desktop bundle includes eight read-only tools for Mail, Calendar, and Contacts.
- The Registry entry now records matching server and package versions. The build checks the archive checksum and keeps preview metadata separate from published releases.
- GitHub Actions runs the test suite on Python 3.12, 3.13, and 3.14 and checks Docker, Compose, and offline tool discovery.
- Added the MIT license, security reporting and contribution guides, Glama maintainer metadata, and a manual Registry publishing workflow.

### Installation

Download `icloud-mcp-0.2.1.mcpb` for a local desktop host. Follow the [installation guide](https://github.com/Maggonory1/icloud-mcp/blob/v0.2.1/REGISTRY.md) to verify its SHA-256 before entering credentials. For all seven iCloud services, see the [Docker guide](https://github.com/Maggonory1/icloud-mcp/blob/v0.2.1/README.md).

## [0.2.0](https://github.com/Maggonory1/icloud-mcp/releases/tag/v0.2.0) — 2026-12-13

### Added

- Create isolated Docker Compose profiles for multiple Apple Accounts with the interactive installer.
- Browse Notes and Photos, read unlocked notes and small photo versions, and optionally create notes and albums.
- Authorize remote clients with OAuth, dynamic registration, and PKCE S256. Review permissions and disconnect clients in the HTTPS owner dashboard.
- Queue plain-text email with up to five attachments totaling 1 MB. The owner reviews each message before SMTP submission.

### Upgrading

The original five services and static tokens remain available. Optional libraries, the dashboard, OAuth, and outbound mail require explicit configuration. Read the [feature guide](FEATURES.md) before enabling them. The base profile offers 12 read tools and up to 32 tools with every feature enabled.

## [0.1.0](https://github.com/Maggonory1/icloud-mcp/tree/24b1a5c) — 2026-12-13

Initial public code snapshot, before GitHub Releases.

- Connected Mail, Calendar, Contacts, Drive, and Reminders via IMAP, CalDAV, CardDAV, and a trusted web session.
- Provided Docker Compose deployment, an SSH bridge, HTTPS access, and a separate read-only endpoint.
- Included 23 tools with writes enabled, 12 read tools by default, and English installation and troubleshooting guides.
