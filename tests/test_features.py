import asyncio
import base64
import hashlib
import re
from contextlib import contextmanager
from types import SimpleNamespace as NS
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

import pytest
from starlette.testclient import TestClient

from icloud_mcp.config import InputError, Settings
from icloud_mcp.library import Library
from icloud_mcp.outbox import Attachment, Outbox
from icloud_mcp.server import build, http_app
from icloud_mcp.web import Web

URL = "https://cloud.example.com"
CALLBACK = "https://client.example.org/callback"
OWNER = "x" * 64
VERIFIER = "Z" * 48
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "cloud.example.com")
    return Settings("owner@example.com", "fake", "mail@example.com", "t" * 64,
                    str(tmp_path), True, True, True, True)


@contextmanager
def server(settings):
    app = http_app(settings, origin=URL, owner=OWNER, callbacks=[CALLBACK])
    with TestClient(app, base_url=URL, follow_redirects=False) as client:
        yield client


def request_tools(c, token):
    return c.post("/mcp", json={"id": 1, "jsonrpc": "2.0", "method": "tools/list"},
                  headers={"Authorization": "Bearer " + token, "Accept": "application/json, text/event-stream"})


def action(c, **fields):
    return c.post("/admin", headers={"Origin": URL}, data=fields)


def login(c):
    response = action(c, action="login", owner=OWNER)
    assert response.status_code == 303
    assert "HttpOnly" in response.headers["set-cookie"] and "Secure" in response.headers["set-cookie"]
    return csrf(c.get("/admin"))


def csrf(response):
    return re.search('name="csrf" value="([^"]+)"', response.text)[1]


def authorize(c, scope="icloud.read", approve=True, basic=False):
    response = c.post("/register", json={"redirect_uris": [CALLBACK], "client_name": "<Studio>",
                       "grant_types": ["authorization_code", "refresh_token"],
                       "scope": scope, "token_endpoint_auth_method": "client_secret_basic" if basic else "none"})
    assert response.status_code == 201, response.text
    cid = response.json()["client_id"]
    auth = (cid, response.json()["client_secret"]) if basic else None
    params = dict(client_id=cid, response_type="code", redirect_uri=CALLBACK, state="client-state",
                  scope=scope, code_challenge=CHALLENGE, code_challenge_method="S256", resource=URL + "/mcp")
    assert c.get("/authorize", params={**params, "redirect_uri": "https://other.example.com"}).status_code == 400
    response = c.get("/authorize", params=params)
    assert response.status_code == 302, response.text
    location = response.headers["location"]
    assert location.startswith(URL + "/admin?consent="), location
    ticket = parse_qs(urlsplit(location).query)["consent"][0]
    login(c)
    review = c.get(location)
    assert "&lt;Studio&gt;" in review.text
    fields = dict(action="allow" if approve else "deny", id=ticket, csrf=csrf(review))
    response = action(c, **fields)
    assert action(c, **fields).status_code == 410
    redirect = response.headers["location"]
    assert redirect.startswith(CALLBACK + "?")
    query = parse_qs(urlsplit(redirect).query)
    assert query["state"] == ["client-state"]
    if not approve:
        assert query["error"] == ["access_denied"] and "code" not in query
        return
    data = dict(client_id=cid, grant_type="authorization_code", redirect_uri=CALLBACK,
                code=query["code"][0], code_verifier=VERIFIER, resource=URL + "/mcp")
    if basic:
        data.pop("client_id")
    assert c.post("/token", auth=auth, data={**data, "code_verifier": "wrong"}).status_code == 400
    assert c.post("/token", data={**data, "resource": "https://other.example.com/mcp"}).status_code == 400
    response = c.post("/token", data=data, auth=auth)
    assert response.status_code == 200, response.text
    assert c.post("/token", data=data, auth=auth).status_code == 400
    return cid, response.json()


def test_oauth_discovery_and_rotation(settings):
    with server(settings) as c:
        assert "resource_metadata" in c.post("/mcp").headers["www-authenticate"]
        for suffix in ("", "/mcp"):
            assert c.get("/.well-known/oauth-protected-resource" + suffix).json()["resource"] == URL + "/mcp"
        auth = c.get("/.well-known/oauth-authorization-server").json()
        assert auth["code_challenge_methods_supported"] == ["S256"]
        assert c.post("/register", json={"redirect_uris": ["https://other.example.com"]}).status_code == 400
        cid, tokens = authorize(c)
        result = request_tools(c, tokens["access_token"]).json()["result"]["tools"]
        assert len(result) == 18 and all(t["annotations"]["readOnlyHint"] for t in result)
        assert len(request_tools(c, settings.token).json()["result"]["tools"]) == 32
    with server(settings) as c:
        data = dict(client_id=cid, grant_type="refresh_token", refresh_token=tokens["refresh_token"])
        assert c.post("/token", data={**data, "scope": "icloud.write"}).status_code == 400
        fresh = c.post("/token", data=data).json()
        assert fresh["refresh_token"] != tokens["refresh_token"]
        assert request_tools(c, tokens["access_token"]).status_code == 401
        assert request_tools(c, fresh["access_token"]).status_code == 200
        assert c.post("/token", data=data).status_code == 400
        assert request_tools(c, fresh["access_token"]).status_code == 401


def test_oauth_owner_and_revocation(settings):
    with server(settings) as c:
        authorize(c, approve=False)
        cid, tokens = authorize(c, "icloud.read icloud.write")
        assert len(request_tools(c, tokens["access_token"]).json()["result"]["tools"]) == 32
        assert c.post("/revoke", data={"token": tokens["refresh_token"], "client_id": cid}).status_code == 200
        assert request_tools(c, tokens["access_token"]).status_code == 401
        cid, tokens = authorize(c)
        dashboard = c.get("/admin")
        assert cid in dashboard.text
        assert action(c, action="revoke", id=cid, csrf=csrf(dashboard)).status_code == 303
        assert request_tools(c, tokens["access_token"]).status_code == 401


def test_panel_and_smtp_approval(settings, monkeypatch):
    smtp = MagicMock()
    monkeypatch.setattr("icloud_mcp.outbox.smtplib.SMTP", smtp)
    with server(settings) as c:
        assert c.get("/admin", headers={"Host": "other.example.com"}).status_code == 421
        assert c.post("/admin", data={"action": "login", "owner": OWNER}).status_code == 403
        assert action(c, action="login", owner=settings.token).status_code == 403
        assert settings.username not in c.get("/admin").text
        response = c.post("/mcp", headers={"Authorization": "Bearer " + settings.token,
                          "Accept": "application/json, text/event-stream"},
                          json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                "params": {"name": "mail_prepare_send", "arguments": {
                                    "to": "test@example.com", "subject": "Review", "body": "<script>bad</script>",
                                    "attachments": [{"filename": "sample.txt", "content_base64": "SGk="}]}}})
        result = response.json()["result"]
        assert not result["isError"], result
        key = result["structuredContent"]["id"]
        assert not smtp.called
        token = login(c)
        page = c.get("/admin")
        assert "&lt;script&gt;" in page.text and "sample.txt" in page.text
        assert action(c, action="send", id=key).status_code == 403
        assert action(c, action="download", index="0", id=key, csrf=token).content == b"Hi"
        assert not smtp.called
        assert action(c, action="send", id=key, csrf=token).status_code == 303
        assert action(c, action="send", id=key, csrf=token).status_code == 409
        client = smtp.return_value.__enter__.return_value
        client.starttls.assert_called_once()
        client.send_message.assert_called_once()
        sent = client.send_message.call_args.args[0]
        assert list(sent.iter_attachments())[0].get_payload(decode=True) == b"Hi"
        assert action(c, action="logout", csrf=token).status_code == 303
        assert settings.username not in c.get("/admin").text


@pytest.mark.parametrize("to,file", [("a@example.com\nBcc:b@example.com", "ok"), ("a@example.com", "../s")])
def test_mail_rejects_unsafe_input(settings, to, file):
    with pytest.raises(InputError):
        Outbox(settings).prepare(to, "hello", "text", [Attachment(filename=file, content_base64="YQ==")])


def test_library(settings):
    web = Web(settings)
    api = web.api = MagicMock()
    lib = Library(web)
    note = NS(id="note", title="Title", is_locked=False, is_deleted=False, modified_at=None,
              folder_id="folder", text="body")
    api.notes.get.return_value = note
    api.notes.recents.return_value = [note, note]
    api.notes.create_note.return_value = note
    assert lib.notes(limit=1)["next_offset"] == 1
    assert lib.read_note("note")["text"] == "body"
    assert lib.create_note("folder", "Title") == {"note_id": "note"}
    note.is_locked = True
    with pytest.raises(InputError):
        lib.read_note("note")
    resource = NS(filename="img.jpg", size=2, url="sensitive")
    photo = NS(id="asset", filename="img.jpg", item_type="image", asset_date=MagicMock(),
               dimensions=(1, 1), resources={"original": resource}, download=MagicMock(return_value=b"hi"))
    api.photos.all.__iter__.return_value = iter([photo])
    api.photos.all.get.return_value = photo
    assert "sensitive" not in str(lib.photos())
    assert lib.read_photo("asset")["content_base64"] == "aGk="
    resource.size = 2_000_000
    with pytest.raises(InputError):
        lib.read_photo("asset")
    photo.download.assert_called_once()
    settings.writes = False
    with pytest.raises(InputError):
        lib.create_album("test")
    assert len(asyncio.run(build(settings).list_tools())) == 18


def test_account_isolation_and_basic_auth(settings):
    with server(settings) as c:
        cid, tokens = authorize(c, basic=True)
        assert request_tools(c, tokens["access_token"]).status_code == 200
    settings.username = "other@example.com"
    with server(settings) as c:
        assert request_tools(c, tokens["access_token"]).status_code == 401
        login(c)
        assert cid not in c.get("/admin").text


def test_queue_expiry_and_size(settings, monkeypatch):
    outbox = Outbox(settings)
    with pytest.raises(InputError):
        outbox.prepare("test@example.org", "Large", "Test", [
            Attachment(filename="large.bin", content_base64="A" * 1_333_340)])
    item = outbox.prepare("test@example.org", "Expires", "Test")
    monkeypatch.setattr("icloud_mcp.outbox.time.monotonic", lambda: float("inf"))
    assert not outbox.snapshot()
    with pytest.raises(InputError):
        outbox.resolve(item["id"], True)


def test_security_defaults(settings):
    with pytest.raises(ValueError):
        http_app(settings)
    with pytest.raises(ValueError):
        http_app(settings, origin=URL, owner=settings.token)
    with pytest.raises(ValueError):
        http_app(settings, origin=URL, owner=OWNER, callbacks=["http://public.example.com/cb"])


def test_tool_documentation(settings):
    with server(settings) as client:
        tools = request_tools(client, settings.token).json()["result"]["tools"]
    assert len(tools) == 32
    by_name = {tool["name"]: tool for tool in tools}
    for tool in tools:
        assert "Returns " in tool["description"], tool["name"]
        for key, field in tool["inputSchema"]["properties"].items():
            assert field.get("description"), (tool["name"], key)

    def description(name, key):
        return by_name[name]["inputSchema"]["properties"][key]["description"]

    assert "mail_search" in description("mail_read", "uid")
    assert "calendar_events" in description("calendar_delete", "uid")
    assert "includes" in description("reminders_list", "completed")
    assert "reopens" in description("reminders_update", "completed")
    assert "pending_owner_approval" in by_name["mail_prepare_send"]["description"]


@pytest.mark.parametrize("allow_mail", [False, True])
def test_duet_review_access_only(settings, monkeypatch, allow_mail):
    monkeypatch.setenv("ICLOUD_DUET_MAIL_QUEUE", str(allow_mail))
    duet_token = "b" * 64
    app = http_app(settings, duet_token, "cloud.example.com", origin=URL, owner=OWNER)
    with TestClient(app, base_url=URL, follow_redirects=False) as c:
        headers = {"Authorization": "Bearer " + duet_token, "Accept": "application/json, text/event-stream"}

        def rpc(method, **params):
            return c.post(
                "/duet/mcp",
                headers=headers,
                json={"id": 1, "jsonrpc": "2.0", "method": method, "params": params},
            ).json()

        tools = rpc("tools/list")["result"]["tools"]
        assert {t["name"] for t in tools if not t["annotations"]["readOnlyHint"]} == (
            {"mail_prepare_send"} if allow_mail else set()
        )
        assert rpc("tools/call", name="drive_delete", arguments={})["result"]["isError"]
        result = rpc(
            "tools/call",
            name="mail_prepare_send",
            arguments={"to": "test@example.org", "subject": "TEST", "body": "Example"},
        )["result"]
        if not allow_mail:
            assert result["isError"]
            return
        assert result["structuredContent"]["sent"] is False
        key = result["structuredContent"]["id"]
        assert (
            c.post("/admin", headers={"Origin": URL}, data={"action": "send", "id": key}).status_code == 403
        )
        csrf_token = login(c)
        assert "test@example.org" in c.get("/admin").text
        assert action(c, action="discard", id=key, csrf=csrf_token).status_code == 303
        assert "test@example.org" not in c.get("/admin").text


def test_duet_inline_requires_queue(settings, monkeypatch):
    monkeypatch.setenv("ICLOUD_DUET_MAIL_INLINE", "true")
    monkeypatch.setenv("ICLOUD_DUET_MAIL_QUEUE", "false")
    with pytest.raises(ValueError, match="requires the Duet mail review queue"):
        http_app(settings, "b" * 64, "duet.example.org", origin=URL, owner=OWNER)


def test_duet_queue_requires_owner_outbox(settings, monkeypatch):
    from dataclasses import replace

    monkeypatch.setenv("ICLOUD_DUET_MAIL_QUEUE", "true")
    with pytest.raises(ValueError, match="requires the owner outbox"):
        http_app(replace(settings, send=False), "b" * 64, "duet.example.org", origin=URL, owner=OWNER)


def test_reserved_address_never_reaches_smtp(settings, monkeypatch):
    smtp = MagicMock()
    monkeypatch.setattr("icloud_mcp.outbox.smtplib.SMTP", smtp)
    box = Outbox(settings)
    key = box.prepare("review@example.INVALID", "Test", "Test message")["id"]
    with pytest.raises(InputError, match="Test addresses"):
        box.resolve(key, True)
    assert key not in box.snapshot()
    smtp.assert_not_called()
