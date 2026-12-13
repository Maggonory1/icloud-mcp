from .config import InputError
import imaplib
import re
import ssl
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser

MAX_MESSAGE = 2_000_000


def bounded(limit: int, offset: int = 0):
    if not 1 <= limit <= 100 or offset < 0:
        raise InputError("limit must be 1..100; offset must be nonnegative.")


def quote(value: str) -> str:
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise InputError("Control characters are not allowed.")
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def checked(result):
    status, data = result
    if status != "OK":
        raise InputError("iCloud IMAP request failed.")
    return data


class Mail:
    def __init__(self, settings):
        self.s = settings

    @contextmanager
    def connect(self, mailbox=None):
        self.s.require_dav()
        with imaplib.IMAP4_SSL("imap.mail.me.com", 993, ssl_context=ssl.create_default_context(), timeout=30) as conn:
            checked(conn.login(self.s.mail_username, self.s.app_password))
            if mailbox is not None:
                checked(conn.select(quote(mailbox), readonly=True))
            yield conn

    def folders(self):
        with self.connect() as conn:
            return {"folders": [row.decode("utf-8", "replace") for row in checked(conn.list()) if row]}

    @staticmethod
    def parse(raw: bytes, body=False):
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        result = {key: str(msg.get(key, "")) for key in ("Subject", "From", "To", "Date", "Message-ID")}
        if body:
            part = msg.get_body(preferencelist=("plain", "html"))
            content = part.get_content() if part else ""
            result.update(body=str(content)[:100_000], body_truncated=len(str(content)) > 100_000,
                          content_type=part.get_content_type() if part else "text/plain",
                          attachments=[p.get_filename() for p in msg.iter_attachments()])
        return result

    def search(self, mailbox: str = "INBOX", subject: str = "", sender: str = "", unseen: bool = False, limit: int = 20, offset: int = 0):
        bounded(limit, offset)
        criteria = ["ALL"]
        for key, value in (("SUBJECT", subject), ("FROM", sender)):
            if value:
                if not value.isascii():
                    raise InputError("IMAP header search currently supports ASCII; read messages for Unicode text.")
                criteria.extend((key, quote(value)))
        if unseen:
            criteria.append("UNSEEN")
        with self.connect(mailbox) as conn:
            ids = checked(conn.uid("search", None, *criteria))[0].split()[::-1]
            rows = []
            for uid in ids[offset:offset + limit]:
                data = checked(conn.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM TO DATE MESSAGE-ID)])"))
                raw = next((x[1] for x in data if isinstance(x, tuple)), None)
                if raw is not None:
                    rows.append({"uid": uid.decode(), **self.parse(raw)})
            return {"messages": rows, "total": len(ids), "uidvalidity": conn.response("UIDVALIDITY")[1],
                    "next_offset": offset + limit if offset + limit < len(ids) else None}

    def read(self, uid: str, mailbox: str = "INBOX"):
        if not re.fullmatch(r"[1-9][0-9]*", uid):
            raise InputError("uid must be a positive integer from mail_search.")
        with self.connect(mailbox) as conn:
            meta = checked(conn.uid("fetch", uid, "(RFC822.SIZE)"))
            size = re.search(rb"RFC822.SIZE (\d+)", b" ".join(x for x in meta if isinstance(x, bytes)))
            if size is None:
                raise InputError("Message not found.")
            if int(size[1]) > MAX_MESSAGE:
                raise InputError("Message exceeds the 2 MB read limit; use its header from mail_search.")
            data = checked(conn.uid("fetch", uid, "(BODY.PEEK[])"))
            raw = next((x[1] for x in data if isinstance(x, tuple)), None)
            if raw is None:
                raise InputError("Message not found.")
            return {"uid": uid, **self.parse(raw, body=True)}
