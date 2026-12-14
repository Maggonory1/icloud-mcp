# Contributing to iCloud MCP

Use [issues](https://github.com/Maggonory1/icloud-mcp/issues) for reproducible bugs and feature ideas. For security issues, follow [SECURITY.md](SECURITY.md).

## Local setup

Fork the repository, clone your fork, and create a branch. Use Python 3.12 or newer and a clean virtual environment. These commands work in a POSIX shell.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
python scripts/build_bundle.py --check
```

On Windows, create the environment with `py -3.13 -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1`. Docker checks require Docker Engine and Compose v2.

```bash
docker compose config -q
docker build -t icloud-mcp-check .
docker run --rm --network none -i icloud-mcp-check python -m icloud_mcp stdio < tests/discovery.jsonl
```

Expect an initialization response and a list of 12 default read tools from the Docker image. Test discovery and the automated suite require no Apple account. Use mocks for provider calls and SMTP. Keep tests independent of local secrets, providers, and live mail delivery.

## Pull requests

1. Keep each change focused. Describe the problem, behavior change, and how you tested it.
2. Add regression tests where relevant. For new tools, check read-only behavior, input validation, account isolation, and provider error redaction.
3. Update [TOOLS.md](TOOLS.md) and the relevant setup instructions when behavior changes. Keep project documentation in English.
4. Review `git diff --cached`. Remove real account data, tokens, generated bundles, signed links, and local server settings.
5. Open a pull request against `main` and check the CI results. Include only sanitized examples.

The Registry checksum identifies the published artifact. When changing packaged files, follow the [release process](REGISTRY.md) and coordinate the version with the maintainer. Do not replace an existing published bundle.
