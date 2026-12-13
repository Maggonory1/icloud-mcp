"""Relay a local stdio MCP session to the one server over an SSH exec channel.

Executed on the Linux host by SSH; credentials never leave that host.
"""
import asyncio

import httpx
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.message import SessionMessage
from mcp.types import JSONRPCMessage

from .config import Settings


async def relay():
    import sys
    import anyio

    settings = Settings.load()
    headers = {"Authorization": "Bearer " + settings.token}
    async with httpx.AsyncClient(headers=headers, timeout=httpx.Timeout(120, connect=15)) as http:
        async with streamable_http_client("http://127.0.0.1:8000/mcp", http_client=http) as (read, write, _):
            async def stdin_to_http():
                while True:
                    line = await anyio.to_thread.run_sync(sys.stdin.buffer.readline, abandon_on_cancel=True)
                    if not line:
                        return
                    message = JSONRPCMessage.model_validate_json(line)
                    await write.send(SessionMessage(message))

            async def http_to_stdout():
                async for item in read:
                    if isinstance(item, Exception):
                        raise item
                    sys.stdout.write(item.message.model_dump_json(by_alias=True, exclude_none=True) + "\n")
                    sys.stdout.flush()

            async with anyio.create_task_group() as group:
                async def until_done(fn):
                    try:
                        await fn()
                    finally:
                        group.cancel_scope.cancel()
                group.start_soon(until_done, stdin_to_http)
                group.start_soon(until_done, http_to_stdout)


if __name__ == "__main__":
    asyncio.run(relay())
