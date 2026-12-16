"""Build a byte-reproducible MCPB and the matching official Registry metadata."""
import argparse
import hashlib
import json
import tomllib
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Maggonory1/icloud-mcp"
NAME = "io.github.Maggonory1/icloud-mcp"
MODULES = ("__init__", "__main__", "bridge", "config", "dav", "library", "mail",
           "inline_mail", "oauth", "outbox", "panel", "server", "tool_docs", "web")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Verify the published or staged metadata")
    mode.add_argument("--preview", action="store_true", help="Stage metadata for a future release")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    manifest = json.loads((ROOT / "packaging/manifest.json").read_text(encoding="utf-8"))
    if manifest["version"] != version:
        raise SystemExit("Version mismatch between the Python project and the MCPB manifest.")
    output = args.output_dir / f"icloud-mcp-{version}.mcpb"
    output.parent.mkdir(exist_ok=True)
    files = {"manifest.json": "packaging/manifest.json", "desktop.py": "packaging/desktop.py",
             "pyproject.toml": "pyproject.toml", "LICENSE": "LICENSE"}
    for module in MODULES:
        path = f"src/icloud_mcp/{module}.py"
        files[path] = path
    with ZipFile(output, "w", compression=ZIP_STORED) as bundle:
        for name, source in sorted(files.items()):
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            path = ROOT / source
            if path.is_symlink() or ROOT not in path.resolve().parents:
                raise SystemExit(f"Unexpected package path: {source}")
            bundle.writestr(info, path.read_text(encoding="utf-8").encode("utf-8"))
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    metadata = {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": NAME,
        "title": "iCloud MCP",
        "description": "Read iCloud Mail, Calendar and Contacts locally over stdio with an Apple app-specific password.",
        "repository": {"url": REPO, "source": "github"},
        "version": version,
        "packages": [{
            "registryType": "mcpb",
            "version": version,
            "identifier": f"{REPO}/releases/download/v{version}/{output.name}",
            "fileSha256": digest,
            "transport": {"type": "stdio"},
        }],
    }
    target = ROOT / "server.json"
    preview = ROOT / "packaging/server.next.json"
    current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    if current.get("version") == version:
        if current != metadata:
            raise SystemExit("Published version differs. Bump both versions before building a preview.")
    elif args.check:
        if not preview.exists() or json.loads(preview.read_text(encoding="utf-8")) != metadata:
            raise SystemExit("Run python scripts/build_bundle.py --preview and review packaging/server.next.json.")
    else:
        if args.preview:
            target = preview
        target.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{digest}  {output.name}")


if __name__ == "__main__":
    main()
