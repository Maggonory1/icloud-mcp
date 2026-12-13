import os
from dataclasses import dataclass
from pathlib import Path


class InputError(ValueError):
    """An operator-facing validation message, safe to include in a tool response."""


def secret(name: str) -> str:
    filename = os.getenv(name + "_FILE")
    return Path(filename).read_text(encoding="utf-8").strip() if filename else os.getenv(name, "")


@dataclass
class Settings:
    username: str
    app_password: str
    mail_username: str
    token: str
    state: str
    writes: bool
    notes: bool = False
    photos: bool = False
    send: bool = False

    @classmethod
    def load(cls):
        username = os.getenv("ICLOUD_USERNAME", "")
        return cls(username, secret("ICLOUD_APP_PASSWORD"), os.getenv("ICLOUD_MAIL_USERNAME", username),
                   secret("MCP_TOKEN"), os.getenv("ICLOUD_STATE_DIR", "/data"),
                   *(os.getenv("ICLOUD_ENABLE_" + name, "false").lower() == "true"
                     for name in ("WRITES", "NOTES", "PHOTOS", "SEND")))

    def require_dav(self):
        if not self.username or not self.app_password:
            raise InputError("Configure ICLOUD_USERNAME and ICLOUD_APP_PASSWORD_FILE on the server.")

    def require_write(self):
        if not self.writes:
            raise InputError("Writes are disabled. Set ICLOUD_ENABLE_WRITES=true on the server.")
