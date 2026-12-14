"""Check the distributed launcher without an Apple account or network calls."""
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


def test_bundle_discovery(tmp_path):
    subprocess.run(
        [sys.executable, "scripts/build_bundle.py", "--check", "--output-dir", str(tmp_path)],
        cwd=ROOT, check=True,
    )
    package = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))["packages"][0]
    with ZipFile(tmp_path / package["identifier"].split("/")[-1]) as archive:
        archive.extractall(tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["user_config"]["password"]["sensitive"] is True
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ICLOUD_", "MCP_"))}
    env["PYTHONPATH"] = str(tmp_path / "src")
    for feature in ("WRITES", "NOTES", "PHOTOS", "SEND"):
        env[f"ICLOUD_ENABLE_{feature}"] = "true"
    process = subprocess.run(
        [sys.executable, manifest["server"]["entry_point"]], cwd=tmp_path, env=env,
        input=(ROOT / "tests/discovery.jsonl").read_bytes(), capture_output=True,
        timeout=60, check=True,
    )
    responses = [json.loads(line) for line in process.stdout.splitlines()]
    tools = next(r["result"]["tools"] for r in responses if r.get("id") == 2)
    assert {tool["name"] for tool in tools} == {
        "mail_folders", "mail_search", "mail_read", "calendar_list", "calendar_events",
        "contacts_addressbooks", "contacts_list", "contacts_get",
    }
    assert all(tool["annotations"]["readOnlyHint"] for tool in tools)
