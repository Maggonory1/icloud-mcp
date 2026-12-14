# Changelog

## Unreleased

- Documented use cases, results and input fields for all 32 tools in MCP discovery.
- Separated development bundle metadata from the published Registry entry.

- Added GitHub Actions checks for Python, Docker, Compose, and offline tool discovery.
- Added security reporting and contribution guides.
- Packaged the v0.2.0 server with an eight-tool read-only desktop launcher and added a manual MCP Registry publishing workflow.

- Added the MIT license to the repository, Python package metadata, and Docker build.
- Added Glama maintainer metadata.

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
