"""Short-lived messages. One-time review via the owner panel or a Duet form."""
import base64
import binascii
import hashlib
import re
import secrets
import smtplib
import ssl
import threading
import time
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from pydantic import BaseModel, ConfigDict, Field

from .config import InputError


class Attachment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(description="Simple filename up to 120 characters without a directory path.")
    content_base64: str = Field(description="Nonempty standard Base64 file content without a data URL prefix.")


@dataclass(frozen=True)
class Pending:
    message: EmailMessage
    expires: float
    body: str
    files: tuple
    duet: bool = False


class Outbox:
    def __init__(self, settings):
        self.settings = settings
        self.lock = threading.Lock()
        self.pending = {}
        self.reviewing = set()

    def prune(self):
        for key, item in list(self.pending.items()):
            if item.expires <= time.monotonic():
                del self.pending[key]

    def snapshot(self):
        with self.lock:
            self.prune()
            return self.pending.copy()

    def prepare(self, to: str, subject: str, body: str,
                attachments: list[Attachment] | None = None) -> dict[str, object]:
        return self._prepare(to, subject, body, attachments, False)

    def prepare_duet(self, to: str, subject: str, body: str,
                     attachments: list[Attachment] | None = None) -> dict[str, object]:
        return self._prepare(to, subject, body, attachments, True)

    def _prepare(self, to, subject, body, attachments, duet):
        self.settings.require_write()
        self.settings.require_dav()
        if not self.settings.send:
            raise InputError("Outbound mail is disabled.")
        if (len(to) > 254 or not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}", to)
                or ".." in to or not subject.strip() or len(subject) > 250
                or any(ord(c) < 32 or ord(c) == 127 for c in subject)
                or not body.strip() or len(body) > 100_000):
            raise InputError("Supply one plain email address, a short subject and a plain-text body.")
        if len(attachments or []) > 5:
            raise InputError("Maximum of five attachments.")
        msg = EmailMessage()
        msg["To"], msg["Subject"], msg["From"] = to, subject, self.settings.mail_username
        msg["Message-ID"] = make_msgid(domain=self.settings.mail_username.split("@")[-1])
        msg.set_content(body)
        files = []
        size = 0
        for part in attachments or []:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,119}", part.filename):
                raise InputError("Use a simple filename without paths or control characters.")
            if len(part.content_base64) > 1_333_336:
                raise InputError("Attachments must total at most 1 MB.")
            try:
                data = base64.b64decode(part.content_base64, validate=True)
            except (ValueError, binascii.Error):
                raise InputError("Invalid Base64 attachment.") from None
            size += len(data)
            if not data or size > 1_000_000:
                raise InputError("Attachments must be nonempty and total at most 1 MB.")
            files.append((part.filename, data, hashlib.sha256(data).hexdigest()))
            msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=part.filename)
        key = secrets.token_urlsafe(24)
        with self.lock:
            self.prune()
            if len(self.pending) >= 10:
                raise InputError("Outbox full. Review pending messages in the owner panel.")
            self.pending[key] = Pending(msg, time.monotonic() + 600, body, tuple(files), duet)
        return {"id": key, "status": "pending_owner_approval", "sent": False, "expires_in": 600}

    def resolve(self, key, approve):
        with self.lock:
            self.prune()
            item = self.pending.pop(key, None)
        if item is None:
            raise InputError("Message expired or already reviewed.")
        if not approve:
            return
        self.settings.require_write()
        if not self.settings.send:
            raise InputError("Outbound mail is disabled.")
        if str(item.message["To"]).lower().endswith(".invalid"):
            raise InputError("Test addresses cannot receive mail.")
        item.message["Date"] = formatdate(usegmt=True)
        with smtplib.SMTP("smtp.mail.me.com", 587, timeout=25) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(self.settings.mail_username, self.settings.app_password)
            smtp.send_message(item.message, from_addr=self.settings.mail_username,
                              to_addrs=[str(item.message["To"])])
