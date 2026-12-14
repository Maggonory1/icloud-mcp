"""Local stdio entry point for the read-only MCPB distribution."""
import os
from tempfile import TemporaryDirectory

from icloud_mcp.config import Settings
from icloud_mcp.server import build


def main():
    account = os.getenv("ICLOUD_USERNAME", "")
    # Ignore inherited service tokens, file-based secrets and server write flags.
    with TemporaryDirectory(prefix="icloud-mcp-") as directory:
        settings = Settings(account, os.getenv("ICLOUD_APP_PASSWORD", ""),
                            os.getenv("ICLOUD_MAIL_USERNAME") or account, "", directory, False)
        server = build(settings, read_only=True)
        for name in ("drive_list", "drive_read", "reminders_lists", "reminders_list"):
            server.remove_tool(name)
        server.run(transport="stdio")


if __name__ == "__main__":
    main()
