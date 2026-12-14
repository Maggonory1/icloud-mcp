# Install the iCloud MCP desktop bundle

The [official Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Maggonory1%2Ficloud-mcp/versions/0.2.0) uses the name `io.github.Maggonory1/icloud-mcp`. Each user runs their own local server over stdio. The Registry distributes package metadata. You do not need a public hostname, a shared iCloud account, or a VPS.

## Install and verify

1. Use a desktop host that supports MCPB 0.4 bundles with the `uv` runtime. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if the host does not provide it. Python 3.12 or newer is required. The first launch needs network access to install dependencies.
2. Download `icloud-mcp-0.2.0.mcpb` from [GitHub Releases](https://github.com/Maggonory1/icloud-mcp/releases/tag/v0.2.0). Verify the SHA-256 against `packages[0].fileSha256` in [server.json](server.json). Run `sha256sum icloud-mcp-0.2.0.mcpb` on Linux, `shasum -a 256 icloud-mcp-0.2.0.mcpb` on macOS, or `Get-FileHash .\icloud-mcp-0.2.0.mcpb -Algorithm SHA256` in PowerShell. Stop if the values differ.
3. Open the bundle with your host or use its local extension installer. Review the permissions before enabling it.
4. Create a dedicated [Apple app-specific password](https://support.apple.com/en-us/102654). In the host's extension settings, enter the Apple Account email, an optional separate iCloud Mail address, and the app-specific password. Keep your main Apple password and two-factor codes out of the client and chat.
5. Ask the client to list your iCloud calendars or mail folders. If discovery works but a provider rejects the login, check the account, mail address, and app-specific password. To disconnect, remove the extension, delete stored configuration in your host, and revoke the app-specific password with Apple.

The client can read personal data and may forward results to its model provider. Review its data handling policy. The read-only restriction is enforced by the launcher. Protect the password independently.

## Included tools

| Service | Tools |
|---|---|
| Mail | `mail_folders`, `mail_search`, `mail_read` |
| Calendar | `calendar_list`, `calendar_events` |
| Contacts | `contacts_addressbooks`, `contacts_list`, `contacts_get` |

The bundle exposes eight read-only tools. For Drive, Reminders, Notes, Photos, approved sending, writes, or remote clients, use the [self-hosted Docker guide](README.md). A local stdio bundle requires a compatible host on the same computer.

## Reproduce and publish a release

The bundle was added to v0.2.0 after the original tag. The server modules match the tag. Use [the original packaging commit](https://github.com/Maggonory1/icloud-mcp/tree/890d1edb65041dbf6c030f13abe0ef6002a674d4) for the desktop launcher, license, and build files. For subsequent versions, include those files in the release commit.

1. Keep the versions in `pyproject.toml` and `packaging/manifest.json` in sync. Use a new version for changed package contents. Review the file allowlist in `scripts/build_bundle.py`. Never include operator settings, sessions, or secrets.
2. During development, run `python scripts/build_bundle.py --preview` to generate the archive in `dist/` and stage its metadata in `packaging/server.next.json`. Keep the published `server.json` intact until release. The script normalizes line endings, ordering, timestamps, and permissions. Run `python scripts/build_bundle.py --check` and `python -m pytest -q`. The discovery test uses the extracted bundle without Apple credentials.
3. At release time, run `python scripts/build_bundle.py` to update `server.json` and remove the matching preview file from Git. Check the manifest with `mcpb validate packaging/manifest.json` and the metadata with `mcp-publisher validate server.json`. Review the checksum and commit the metadata alongside the source. Wait for [CI](https://github.com/Maggonory1/icloud-mcp/actions/workflows/ci.yml) to pass.
4. Create the matching GitHub release. Upload the archive once using `gh release upload v0.2.0 dist/icloud-mcp-0.2.0.mcpb` with the new version substituted. Never overwrite a published artifact.
5. Run [Publish to MCP Registry](https://github.com/Maggonory1/icloud-mcp/actions/workflows/publish-registry.yml) manually from `main`. It verifies the release URL, archive checksum, and publisher checksum, then uses [GitHub OIDC](https://modelcontextprotocol.io/registry/github-actions). No Apple secrets or long-lived Registry tokens are needed.
6. Check the Registry entry for the published version, package URL, and SHA-256. If the job fails, check whether the version already exists before retrying. See the [Registry package requirements](https://modelcontextprotocol.io/registry/package-types) for the MCPB format.
