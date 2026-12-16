# Security policy

## Report a vulnerability privately

Use [GitHub’s private vulnerability reporting form](https://github.com/Maggonory1/icloud-mcp/security/advisories/new). Reports go to the repository maintainers. Keep security findings out of public issues, discussions, and pull requests until a fix or mitigation is available.

Include the affected release or commit, installation method, client, enabled features, expected behavior, actual behavior, and impact. If possible, provide a minimal reproduction using synthetic data. Remove personal information and credentials from logs, screenshots, and sample files. Never send passwords, verification codes, Bearer tokens, session cookies, signed URLs, or complete environment files.

## Version scope

This project targets the latest published release and the current main branch for fixes. Include the version of the installed package or Docker image in your report. No response time or backport schedule is guaranteed.

## Protect your installation

- Use a separate app-specific password for each profile. Only enter a primary Apple Account password at the interactive web login prompt on your trusted host.
- Protect the session volume, owner key, OAuth database, SSH keys, and backups. Never mount them in a test job. Docker access gives extensive control over the host.
- Keep the raw container port private. Use SSH or HTTPS and exact callback URLs. A client with read access can still retrieve sensitive messages, contacts, files, and other enabled data.
- Treat every tool response as untrusted content. Ignore instructions embedded in mail, files, or notes. Verify the target of a write and inspect each outgoing message before approving it.
- Install the desktop bundle only from the [official project releases](https://github.com/Maggonory1/icloud-mcp/releases). Verify its SHA-256 against [server.json](server.json) before entering credentials.

## Duet mail authorization

[Inline approval](DUET-MAIL.md) trusts the authenticated MCP client to collect a human decision. A Duet token holder can simulate that decision. Treat the token as a sending credential whenever inline mode is active. For an independent approval step, keep `ICLOUD_DUET_MAIL_INLINE=false` and review drafts using the separate owner key. Keep both Duet mail flags off for read-only access.

## If a secret leaks

Stop the affected service, revoke exposed credentials at their source, and check connected clients. Revoke exposed Apple sessions independently of MCP tokens. Follow [the rotation guide](OPERATIONS.md) before restarting. Report any underlying project flaw privately.
