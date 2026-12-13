"""Server-rendered owner dashboard. No scripts, third-party assets or Apple passwords."""
import hmac
import time
from html import escape
from urllib.parse import urlencode, urlsplit

from starlette.concurrency import run_in_threadpool
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

from .config import InputError
from .oauth import Grants, digest, nonce
from .outbox import Outbox

COOKIE = "__Host-icloud-owner"
POLICY = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
          "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
          "X-Content-Type-Options": "nosniff"}
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f2f6fa;color:#173047;font:16px/1.55 system-ui}
main{max-width:800px;margin:auto;padding:4vh 18px}small{letter-spacing:.12em;color:#306980;font-weight:700}
h1,h2,p{margin:0 0 12px}h1{font-size:clamp(26px,5vw,38px);letter-spacing:-.04em}
h2{font-size:19px}section{background:white;margin:16px 0;padding:22px;border:1px solid #d8e3ea;border-radius:16px}
button,input{font:inherit;padding:10px 16px;border-radius:9px;border:1px solid #b3cad5}
button{background:#075d66;color:white;cursor:pointer;margin:6px 8px 0 0;border:0;font-weight:600}
button.alt{background:#e6eff4;color:#244557}input{width:100%;margin:10px 0}
code,pre{font:14px/1.5 monospace}pre{white-space:pre-wrap;background:#f4f7fa;padding:12px}
main{overflow-wrap:anywhere}b{color:#075d66}summary{cursor:pointer}a{color:#075d66}
"""


def page(title, body, status=200):
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title} · iCloud MCP</title>
<style>{STYLE}</style></head><body><main><small>ICLOUD MCP &nbsp; / &nbsp; OWNER</small>
<h1>{title}</h1>{body}</main></body></html>""", status_code=status, headers=POLICY)


def field(name, value):
    return f'<input type="hidden" name="{name}" value="{escape(value)}">'


def go(url="/admin"):
    return RedirectResponse(url, 303, headers=POLICY)


class Panel:
    def __init__(self, settings, origin, owner, callbacks):
        u = urlsplit(origin)
        if (u.scheme != "https" or not u.hostname or u.path or u.query or u.fragment or u.username
                or u.password or len(owner) < 40 or not owner.isascii() or owner == settings.token):
            raise ValueError("Configure an HTTPS origin without path and a separate random owner key.")
        self.origin, self.host, self.owner = origin, u.netloc, owner
        self.s = settings
        self.outbox = Outbox(settings) if settings.send and settings.writes else None
        self.grants = Grants(settings, origin, owner, callbacks) if callbacks else None
        self.sessions = {}
        self.tools = []

    def routes(self):
        routes = [Route("/admin", self.handle, methods=["GET", "POST"])]
        return routes + (self.grants.routes() if self.grants else [])

    async def handle(self, request):
        if request.headers.get("host") != self.host:
            return Response(status_code=421)
        token = request.cookies.get(COOKIE, "")
        now = time.monotonic()
        self.sessions = {k: v for k, v in self.sessions.items() if v[0] > now}
        session = self.sessions.get(digest(token))
        ticket = request.query_params.get("consent", "")
        if request.method == "POST":
            if (request.headers.get("origin") != self.origin or
                    request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded"):
                return Response(status_code=403)
            form = await request.form()
            action = form.get("action")
            key = form.get("id", "")
            if action == "login":
                if not hmac.compare_digest(form.get("owner", "").encode(), self.owner.encode()):
                    return page("Sign-in failed", '<a href="/admin">Try again</a>', 403)
                token = nonce()
                self.sessions[digest(token)] = (now + 900, nonce())
                response = go("/admin" + ("?" + urlencode({"consent": key}) if key else ""))
                response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="lax",
                                    max_age=900, path="/")
                return response
            if not session or form.get("csrf") != session[1]:
                return Response(status_code=403)
            if action == "logout":
                del self.sessions[digest(token)]
                response = go()
                response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
                return response
            if self.grants and action in ("allow", "deny"):
                url = self.grants.consent(key, action == "allow")
                return go(url) if url else page("Request expired", '<a href="/admin">Close</a>', 410)
            if self.grants and action == "revoke":
                self.grants.disconnect(key)
                return go()
            if self.outbox and action == "download":
                item = self.outbox.snapshot().get(key)
                index = form.get("index", "")
                if not item or not index.isdigit() or len(index) != 1 or int(index) >= len(item.files):
                    return Response(status_code=404)
                name, data, _ = item.files[int(index)]
                return Response(data, media_type="application/octet-stream",
                                headers={**POLICY, "Content-Disposition": f'attachment; filename="{name}"'})
            if self.outbox and action in ("send", "discard"):
                try:
                    await run_in_threadpool(self.outbox.resolve, key, action == "send")
                except InputError:
                    return page("No pending message", '<a href="/admin">Back to dashboard</a>', 409)
                except Exception:
                    return page("Delivery unconfirmed",
                                'Check delivery before retrying. <a href="/admin">Back</a>', 502)
                return go("/admin?result=" + action)
            return Response(status_code=400)

        if not session:
            return page("Owner sign-in", f"""<section><form method="post" action="/admin">
{field("action", "login")}{field("id", ticket)}
<label>Server owner key<input type="password" required name="owner" autocomplete="current-password"></label>
<p>Use the key from this server’s owner secret. Never enter an Apple password here.</p>
<button>Sign in</button></form></section>""")

        def form(key, buttons):
            return ('<form method="post" action="/admin">' + field("csrf", session[1])
                    + field("id", key) + buttons + '</form>')

        def button(action, label, alt=False):
            return f'<button class="{"alt" if alt else ""}" name="action" value="{action}">{label}</button>'

        account = f"<p>{escape(self.s.username)} · {escape(self.host)}</p>"
        if ticket and self.grants:
            self.grants.prune()
            row = self.grants.pending.get(ticket)
            if not row:
                return page("Request expired", '<a href="/admin">Close</a>', 410)
            _, client, params = row
            access = ("Read and modify enabled services, including deletion"
                      if "icloud.write" in (params.scopes or []) else "Read all enabled services")
            return page("Review access", account + "<section><h2>" + access + "</h2>"
                        + "<p>Only approve a connection you just started. Verify the callback below.</p>"
                        + f"<p>Client name (unverified) · {escape(client.client_name or 'Unnamed')}</p>"
                        + f"<p>Client ID · {escape(client.client_id)}</p>"
                        + f"<code>{escape(str(params.redirect_uri))}</code>"
                        + form(ticket, button("allow", "Allow access") + button("deny", "Deny", True))
                        + "</section>")

        body = account + "<section><h2>Tool access</h2>"
        body += ("Writes enabled" if self.s.writes else "Read only")
        body += f" · {len(self.tools)} tools · Mail approval {'on' if self.outbox else 'off'}"
        body += "<details><summary>View tools</summary><code>" + ", ".join(self.tools) + "</code></details></section>"
        if self.grants:
            body += "<section><h2>OAuth connections</h2>"
            clients = self.grants.clients()
            if not clients:
                body += "No active connections."
            for (key,) in clients:
                client = await self.grants.get_client(key)
                label = (client.client_name if client else None) or "Unnamed"
                body += f"<p>{escape(label)} · <code>{escape(key)}</code></p>"
                body += form(key, button("revoke", "Disconnect", True))
            body += "</section>"
        if self.outbox:
            body += "<section><h2>Review outgoing mail</h2>"
            result = request.query_params.get("result")
            if result in ("send", "discard"):
                body += "<b>" + ("Submitted to SMTP." if result == "send" else "Discarded.") + "</b>"
            messages = self.outbox.snapshot()
            if not messages:
                body += "<p>No messages awaiting approval.</p>"
            for key, item in messages.items():
                msg = item.message
                body += (f"<hr><p>From · {escape(str(msg['From']))}<br>To · {escape(str(msg['To']))}</p>"
                         f"<bdi>{escape(str(msg['Subject']))}</bdi><pre>{escape(item.body)}</pre>")
                for i, (name, data, checksum) in enumerate(item.files):
                    body += f"<p>{escape(name)} · {len(data)} bytes<br><code>SHA-256 {checksum}</code></p>"
                    body += form(key, field("index", str(i)) + button("download", "Download to review", True))
                body += form(key, button("send", "Approve and send") + button("discard", "Discard", True))
            body += "</section>"
        return page("Dashboard", body + form("", button("logout", "Sign out", True)))
