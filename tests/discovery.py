"""Exercise the stdio handshake and tool discovery without an Apple account."""
import json
from pathlib import Path
import subprocess
import sys
from threading import Timer


def discover(command):
    messages = Path(__file__).with_suffix(".jsonl").read_bytes().splitlines()
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        deadline = Timer(60, child.kill)
        deadline.start()
        try:
            for line in messages:
                request = json.loads(line)
                child.stdin.write(line + b"\n")
                child.stdin.flush()
                if "id" not in request:
                    continue
                while True:
                    data = child.stdout.readline()
                    if not data:
                        raise RuntimeError(f"Missing response to {request['method']}")
                    response = json.loads(data)
                    if response.get("id") == request["id"]:
                        break
                if "error" in response:
                    raise RuntimeError(f"Failed request {request['method']}")
                if request["method"] == "tools/list":
                    tools = response["result"]["tools"]
            child.stdin.close()
            if child.wait() != 0:
                raise RuntimeError("Server exited unsuccessfully")
            return tools
        finally:
            if child.poll() is None:
                child.kill()
            deadline.cancel()


if __name__ == "__main__":
    expected = {
        "mail_folders", "mail_search", "mail_read", "calendar_list", "calendar_events",
        "contacts_addressbooks", "contacts_list", "contacts_get",
    }
    if sys.argv[1] == "docker":
        expected.update({"drive_list", "drive_read", "reminders_lists", "reminders_list"})
    elif sys.argv[1] != "bundle":
        raise SystemExit("Specify bundle or docker followed by the server command")
    tools = discover(sys.argv[2:])
    if len(tools) != len(expected) or {t["name"] for t in tools} != expected:
        raise SystemExit("Unexpected tool list")
    if not all(t["annotations"]["readOnlyHint"] is True for t in tools):
        raise SystemExit("Expected read-only tools")
    print(f"Verified {len(tools)} read-only tools")
