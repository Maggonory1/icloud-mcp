import asyncio
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from icloud_mcp.config import Settings
from icloud_mcp.dav import Contacts, Calendars, apple_url, timestamp
from icloud_mcp.mail import Mail, quote
from icloud_mcp.server import BearerAuth, build, guarded, http_app
from icloud_mcp.web import Web, parts


@pytest.fixture
def settings():
    return Settings("test@example.com", "test-app-password", "mail@example.com", "a" * 64, "/unused", True)


def test_tools_and_schema(settings):
    tools = {t.name: t for t in asyncio.run(build(settings).list_tools())}
    assert len(tools) == 23
    assert tools["mail_search"].inputSchema["properties"]["unseen"]["type"] == "boolean"
    assert tools["mail_search"].inputSchema["properties"]["limit"]["type"] == "integer"
    assert all(t.annotations.readOnlyHint for n, t in tools.items() if n.startswith("mail_"))
    settings.writes = False
    readonly = asyncio.run(build(settings).list_tools())
    assert len(readonly) == 12
    assert all(t.annotations.readOnlyHint for t in readonly)


def test_duet_and_private_use_separate_tokens_and_tool_permissions(settings):
    duet_token = "b" * 64
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    accept = "application/json, text/event-stream"
    duet_headers = {"Authorization": "Bearer " + duet_token, "Host": "duet.example.com", "Accept": accept}
    private_headers = {"Authorization": "Bearer " + settings.token, "Accept": accept}
    app = http_app(settings, duet_token, "duet.example.com")
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.post("/mcp", headers=duet_headers, json=payload).status_code == 401
        assert client.post("/duet/mcp", headers=private_headers, json=payload).status_code == 401
        private_tools = client.post("/mcp", headers=private_headers, json=payload).json()["result"]["tools"]
        duet_tools = client.post("/duet/mcp", headers=duet_headers, json=payload).json()["result"]["tools"]
        expected = {t["name"] for t in private_tools if t["annotations"]["readOnlyHint"]}
        assert len(private_tools) == 23
        assert len(duet_tools) == 12
        assert {t["name"] for t in duet_tools} == expected
        assert all(t["annotations"]["readOnlyHint"] for t in duet_tools)


def test_http_auth_and_mcp_initialize(settings):
    app = BearerAuth(build(settings).streamable_http_app(), settings.token)
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/health").json() == {"status": "ok"}
        payload = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}}
        assert client.post("/mcp", json=payload).status_code == 401
        headers = {"Authorization": "Bearer " + settings.token, "Accept": "application/json, text/event-stream"}
        response = client.post("/mcp", json=payload, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["result"]["serverInfo"]["name"] == "iCloud Personal"
        tools = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert len(tools.json()["result"]["tools"]) == 23
        assert client.post("/mcp", headers={**headers, "Host": "evil.example"}, json=payload).status_code == 421


@pytest.mark.parametrize("token", ["", "short", "o‘" * 40])
def test_refuse_weak_tokens(token):
    with pytest.raises(ValueError):
        BearerAuth(None, token)


def test_mail_reads_preserve_unread(settings, monkeypatch):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    conn.login.return_value = ("OK", [])
    conn.select.return_value = ("OK", [b"1"])
    raw = b"From: sender@example.com\r\nSubject: Example\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nBody"
    conn.uid.side_effect = [("OK", [b"1 (RFC822.SIZE 100)"]), ("OK", [(b"1", raw)])]
    monkeypatch.setattr("icloud_mcp.mail.imaplib.IMAP4_SSL", lambda *a, **k: conn)
    result = Mail(settings).read("1")
    assert result["body"] == "Body"
    conn.select.assert_called_once_with('"INBOX"', readonly=True)
    assert conn.uid.call_args_list[-1].args == ("fetch", "1", "(BODY.PEEK[])")


def test_mail_blocks_oversize_before_download(settings):
    mail = Mail(settings)
    conn = MagicMock()
    conn.uid.return_value = ("OK", [b"1 (RFC822.SIZE 3000000)"])
    @contextmanager
    def connect(*args):
        yield conn
    mail.connect = connect
    with pytest.raises(ValueError, match="2 MB"):
        mail.read("1")
    assert conn.uid.call_count == 1


@pytest.mark.parametrize("value", ['INBOX\r\nEXPUNGE', "\x00", "\x7f"])
def test_imap_injection_rejected(value):
    with pytest.raises(ValueError):
        quote(value)


@pytest.mark.parametrize("url", ["http://contacts.icloud.com/", "https://icloud.com.evil.test/", "https://127.0.0.1/", "https://a.icloud.com:123/", "https://user:pass@a.icloud.com/"])
def test_carddav_rejects_untrusted_urls(url):
    with pytest.raises(ValueError):
        apple_url(url)


def test_contacts_etag_required(settings):
    contacts = Contacts(settings)
    card = "BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Example\r\nEND:VCARD\r\n"
    with pytest.raises(ValueError, match="ETag"):
        contacts.put("book", card, "existing")
    with pytest.raises(ValueError, match="ETag"):
        contacts.delete("book", "existing", "")


def test_carddav_create_conditional(settings):
    contacts = Contacts(settings)
    contacts.book = lambda x: "https://contacts.icloud.com/user/book/"
    contacts.request = MagicMock(return_value=(b"", {"ETag": '"new"'}))
    result = contacts.put("book", "BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Example\r\nEND:VCARD\r\n")
    assert result["etag"] == '"new"'
    assert contacts.request.call_args.kwargs["headers"]["If-None-Match"] == "*"


def test_write_gate_before_provider_calls(settings):
    settings.writes = False
    with pytest.raises(ValueError, match="disabled"):
        Web(settings).drive_delete("file")
    with pytest.raises(ValueError, match="disabled"):
        Calendars(settings).delete("calendar", "uid")


@pytest.mark.parametrize("path", ["../secrets", "/folder/../x", "x\\y", "x\x00y"])
def test_drive_path_validation(path):
    with pytest.raises(ValueError):
        parts(path)


def test_drive_refuses_overwrite(settings):
    web = Web(settings)
    web.node = lambda p: SimpleNamespace(dir=lambda: ["exists.txt"])
    with pytest.raises(ValueError, match="exists"):
        web.drive_write("exists.txt", "aGk=")


def test_web_missing_session_never_password_login(settings, monkeypatch):
    api = SimpleNamespace(session=SimpleNamespace(data={}))
    factory = MagicMock(return_value=api)
    monkeypatch.setattr("icloud_mcp.web.PyiCloudService", factory)
    with pytest.raises(ValueError, match="login"):
        Web(settings).connect()
    assert factory.call_args.kwargs["authenticate"] is False
    assert "password" not in factory.call_args.kwargs


@pytest.mark.parametrize("error_class", [RuntimeError, ValueError])
def test_provider_error_redaction(error_class):
    def fail():
        raise error_class("secret-token-in-url")
    with pytest.raises(ValueError) as error:
        guarded(fail)()
    assert "secret-token" not in str(error.value)


def test_datetime_requires_timezone():
    with pytest.raises(ValueError):
        timestamp("2026-12-11T10:00:00")
    assert timestamp("2026-12-11T10:00:00+05:00").utcoffset().total_seconds() == 18000
