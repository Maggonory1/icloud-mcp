# Changelog

## Unreleased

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
