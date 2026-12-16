import asyncio
import socket
import threading
import time
from contextlib import asynccontextmanager
from unittest.mock import MagicMock

import httpx
import uvicorn
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client

from icloud_mcp import outbox
from icloud_mcp.config import Settings
from icloud_mcp.server import http_app


def test_interactive_mail_roundtrip(monkeypatch, tmp_path):
    """Exercise both transports with real MCP sessions and a fake SMTP sink."""
    cfg = Settings("test@example.org", "fake", "test@example.org", "c" * 64, str(tmp_path), True, send=True)
    duet = "t" * 64
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    host = f"127.0.0.1:{port}"
    monkeypatch.setenv("ICLOUD_DUET_MAIL_QUEUE", "true")
    monkeypatch.setenv("ICLOUD_DUET_MAIL_INLINE", "true")
    smtp = MagicMock()
    monkeypatch.setattr(outbox.smtplib, "SMTP", smtp)
    mail = smtp.return_value.__enter__.return_value.send_message
    app = http_app(cfg, duet, host, origin=f"https://{host}", owner="z" * 64)
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False, log_level="error")
    )

    @asynccontextmanager
    async def connect(cb, private=False):
        addr = url + ("/mcp" if private else "/duet/mcp")
        key = cfg.token if private else duet
        async with httpx.AsyncClient(trust_env=False, headers={"Authorization": "Bearer " + key}) as client:
            async with streamable_http_client(addr, http_client=client) as (read, write, sid):
                async with ClientSession(read, write, elicitation_callback=cb) as session:
                    await session.initialize()
                    assert bool(sid()) == (cb is not None and not private)
                    tools = (await session.list_tools()).tools
                    if not private:
                        assert len(tools) == 14
                        assert {t.name for t in tools if not t.annotations.readOnlyHint} == {
                            "mail_send",
                            "mail_prepare_send",
                        }
                        assert list(
                            next(t for t in tools if t.name == "mail_send").inputSchema["properties"]
                        ) == ["draft_id"]
                    else:
                        assert "mail_send" not in {t.name for t in tools}
                    yield session

    async def call(client, name, **args):
        r = await client.call_tool(name, args)
        assert not r.isError, r.content
        return r.structuredContent

    async def main():
        callback_count = 0

        async def cb(ctx, params):
            nonlocal callback_count
            callback_count += 1
            assert "Decision" in str(params.requestedSchema)
            assert (
                "Test body" in params.message
                and "Subject test" in params.message
                and "example." in params.message
            )
            return types.ElicitResult(action=action, content=content)

        async def prepare(client, **extra):
            args = dict(to="review@example.org", subject="Subject test", body="Test body")
            args.update(extra)
            return (await call(client, "mail_prepare_send", **args))["id"]

        async with connect(None, True) as primary:
            protected = await prepare(primary)
        async with connect(None) as legacy:
            key = await prepare(legacy)
            assert (await call(legacy, "mail_send", draft_id=key))["status"] == "owner_review_required"
        async with connect(cb) as client:
            assert (await call(client, "mail_send", draft_id=protected))["status"] == "expired_or_unavailable"
            for action, content, status in [
                ("decline", None, "declined"),
                ("cancel", None, "cancelled"),
                ("accept", {"send": False}, "confirmation_unchecked"),
                ("accept", {"send": "yes"}, "owner_review_required"),
            ]:
                key = await prepare(client)
                result = await call(client, "mail_send", draft_id=key)
                assert result["sent"] is False and result["status"] == status
                if status != "owner_review_required":
                    assert result["draft_discarded"] is True
                    assert (await call(client, "mail_send", draft_id=key))[
                        "status"
                    ] == "expired_or_unavailable"
                else:
                    assert result["reason"] == "invalid_form_response"
            assert not mail.called
            action, content = "accept", {"send": True}
            for args in [
                dict(attachments=[dict(filename="file.txt", content_base64="YQ==")]),
                dict(body="b" * 3501),
            ]:
                k = await prepare(client, **args)
                assert (await call(client, "mail_send", draft_id=k))["status"] == "owner_review_required"
            assert callback_count == 4
            k = await prepare(client, to="review@example.invalid")
            assert (await call(client, "mail_send", draft_id=k))["status"] == "approval_test_passed"
            assert not mail.called
            key = await prepare(client)
            result = await call(client, "mail_send", draft_id=key)
            assert result["sent"] is True
            assert (await call(client, "mail_send", draft_id=key))["sent"] is False
            assert mail.call_count == 1 and callback_count == 6
            assert mail.call_args.kwargs["to_addrs"] == ["review@example.org"]

    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        asyncio.run(asyncio.wait_for(main(), timeout=35))
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        listener.close()
