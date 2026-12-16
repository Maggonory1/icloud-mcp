"""Interactive mail approval on the authenticated Duet endpoint."""

import asyncio
import json
import logging
import time
import unicodedata
from typing import Annotated

from mcp.server.fastmcp import Context
from pydantic import BaseModel, Field, StrictBool, ValidationError
from starlette.responses import JSONResponse

from .config import InputError


class Decision(BaseModel):
    send: StrictBool = Field(
        title="Send this email once",
        description="Check this box after reviewing the recipient and the entire message.",
    )


def supports_form(caps):
    return isinstance(caps, dict) and (caps == {} or isinstance(caps.get("form"), dict))


class DuetTransport:
    """Keep stateless JSON for older connectors. Form replies need an MCP session and SSE."""

    def __init__(self, legacy, interactive):
        self.legacy, self.interactive = legacy, interactive

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.legacy(scope, receive, send)
        headers = dict(scope["headers"])
        if b"mcp-session-id" in headers:
            return await self.interactive(scope, receive, send)
        if scope["method"] != "POST":
            return await self.legacy(scope, receive, send)
        raw = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            raw.extend(event.get("body", b""))
            if len(raw) > 1_536_000:
                return await JSONResponse({"error": "too large"}, status_code=413)(scope, receive, send)
            if not event.get("more_body"):
                break
        app = self.legacy
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("method") == "initialize":
                caps = data["params"]["capabilities"].get("elicitation")
                enabled = supports_form(caps) and b"text/event-stream" in headers.get(b"accept", b"").lower()
                logging.getLogger("icloud_mcp").info("Duet form support: %s", enabled)
                if enabled:
                    app = self.interactive
        except (AttributeError, KeyError, ValueError, TypeError, RecursionError):
            pass
        first = True

        async def replay():
            nonlocal first
            if first:
                first = False
                return {"type": "http.request", "body": bytes(raw), "more_body": False}
            return await receive()

        return await app(scope, replay, send)


def record_outcome(code):
    # Only a fixed category is logged. No message contents, IDs, or client responses.
    logging.getLogger("icloud_mcp").info("Duet confirmation outcome: %s", code)


def install_mail_send(mcp, outbox, origin):
    def fallback(reason):
        record_outcome(reason)
        return {
            "status": "owner_review_required",
            "reason": reason,
            "sent": False,
            "review_url": origin + "/admin",
            "message": "Inline approval unavailable. Review the pending draft in the owner panel.",
        }

    @mcp.tool(
        name="mail_send",
        description=(
            "Request one-time user approval in Duet to send the exact draft from mail_prepare_send. "
            "Only call for a user-requested send. Display the recipient, subject and entire body first. "
            "The person must explicitly accept the form. Never answer for them. "
            "Check the returned status. Only sent=true confirms SMTP submission. Never retry automatically."
        ),
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": True,
        },
    )
    async def mail_send(
        draft_id: Annotated[str, Field(description="ID from Duet mail_prepare_send, valid for 10 minutes.")],
        ctx: Context,
    ) -> dict[str, object]:
        item = outbox.snapshot().get(draft_id)
        if not item or not item.duet:
            return {"status": "expired_or_unavailable", "sent": False}
        params = ctx.session.client_params
        caps = params.capabilities.elicitation if params else None
        if caps is None or not supports_form(caps.model_dump(exclude_none=True)):
            return fallback("form_not_supported")
        subject, to = str(item.message["Subject"]), str(item.message["To"])
        body = item.body
        # Avoid truncated previews, hidden direction overrides and unreviewed attachments.
        if (
            item.files
            or len(body) > 3500
            or any(unicodedata.category(ch) in ("Cf", "Cc") and ch not in "\n\r\t" for ch in subject + body)
        ):
            return fallback("panel_required_for_content")
        preview = json.dumps({"To": to, "Subject": subject, "Body": body}, ensure_ascii=False, indent=2)
        demo = to.lower().endswith(".invalid")
        prompt = "TEST. No email will be sent." if demo else "Send this email through iCloud?"
        prompt += (
            "\nReview the email, check the box and submit to approve. "
            "Submitting without a check mark discards the draft.\n" + preview
        )
        with outbox.lock:
            if draft_id in outbox.reviewing:
                return {"status": "already_in_review", "sent": False}
            outbox.reviewing.add(draft_id)
        try:
            remaining = min(180, item.expires - time.monotonic())
            if remaining <= 0:
                return {"status": "expired_or_unavailable", "sent": False}
            try:
                result = await asyncio.wait_for(ctx.elicit(prompt, Decision), timeout=remaining)
            except TimeoutError:
                return fallback("form_timeout")
            except ValidationError:
                return fallback("invalid_form_response")
            except Exception:
                return fallback("form_unavailable")
            if result.action == "decline":
                outcome = "declined"
                explanation = "The client returned decline. The server cannot tell who declined."
            elif result.action == "cancel":
                outcome = "cancelled"
                explanation = "The client cancelled the confirmation."
            elif result.action == "accept" and result.data is not None and result.data.send is False:
                outcome = "confirmation_unchecked"
                explanation = "The form was accepted with the send checkbox off."
            elif result.action == "accept" and result.data is not None and result.data.send is True:
                outcome = "approved"
            else:
                return fallback("invalid_form_response")
            approved = outcome == "approved"
            try:
                await asyncio.to_thread(outbox.resolve, draft_id, approved and not demo)
            except InputError:
                return {"status": "expired_or_unavailable", "sent": False}
            except Exception:
                return {
                    "status": "delivery_unconfirmed",
                    "sent": None,
                    "message": "Do not retry. Check delivery first.",
                }
            if not approved:
                record_outcome(outcome)
                return {
                    "status": outcome,
                    "sent": False,
                    "draft_discarded": True,
                    "message": explanation + " Draft discarded. Do not retry automatically.",
                }
            if demo:
                record_outcome("approval_test_passed")
                return {"status": "approval_test_passed", "sent": False}
            record_outcome("submitted_to_smtp")
            return {"status": "submitted_to_smtp", "sent": True}
        finally:
            with outbox.lock:
                outbox.reviewing.discard(draft_id)
