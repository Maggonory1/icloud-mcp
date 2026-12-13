"""Single-owner authorization provider for the MCP SDK's OAuth endpoints."""
import base64
import hashlib
import re
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from mcp.server.auth.provider import (
    AccessToken, AuthorizationCode, AuthorizeError, RefreshToken, RegistrationError,
    TokenError, construct_redirect_uri,
)
from mcp.server.auth.routes import create_auth_routes, create_protected_resource_routes
from mcp.server.auth.settings import ClientRegistrationOptions, RevocationOptions
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyHttpUrl
from starlette.routing import Route


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def nonce():
    return secrets.token_urlsafe(32)


class Grants:
    """One event loop and one local database per server. No await inside a transaction."""

    def __init__(self, settings, origin, owner, callbacks):
        self.origin = origin
        self.resource = origin + "/mcp"
        self.scopes = ["icloud.read"] + (["icloud.write"] if settings.writes else [])
        self.callbacks = set(callbacks)
        for uri in callbacks:
            u = urlsplit(uri)
            if (not u.hostname or u.username or u.password or u.fragment or "*" in uri
                    or (u.scheme != "https" and not (
                        u.scheme == "http" and u.hostname in {"127.0.0.1", "localhost", "::1"}))):
                raise ValueError("Use exact HTTPS or loopback callbacks.")
        binding = digest(settings.username + "\n" + self.resource + "\n" + owner)
        self.cipher = Fernet(base64.urlsafe_b64encode(bytes.fromhex(binding)))
        self.path = Path(settings.state) / ("oauth-" + binding[:20] + ".db")
        self.pending = {}

    def open(self):
        self.db = sqlite3.connect(self.path)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("""CREATE TABLE IF NOT EXISTS records (
            kind TEXT, key TEXT PRIMARY KEY, client TEXT, family TEXT, expiry INTEGER, data BLOB)""")

    def routes(self):
        issuer = AnyHttpUrl(self.origin)
        routes = create_auth_routes(
            self, issuer, client_registration_options=ClientRegistrationOptions(
                enabled=True, valid_scopes=self.scopes, default_scopes=["icloud.read"]),
            revocation_options=RevocationOptions(enabled=True))
        metadata = create_protected_resource_routes(AnyHttpUrl(self.resource), [issuer], self.scopes)
        return routes + metadata + [Route("/.well-known/oauth-protected-resource",
                                         metadata[0].endpoint, methods=["GET", "OPTIONS"])]

    def save(self, kind, key, item, expiry, family=""):
        blob = self.cipher.encrypt(item.model_dump_json().encode())
        self.db.execute("INSERT INTO records VALUES (?,?,?,?,?,?)",
                        (kind, digest(key), item.client_id, family, expiry, blob))

    def fetch(self, kind, key, model):
        row = self.db.execute("SELECT data FROM records WHERE kind=? AND key=? AND expiry>?",
                              (kind, digest(key), time.time())).fetchone()
        return model.model_validate_json(self.cipher.decrypt(row[0])) if row else None

    async def get_client(self, client_id):
        client = self.fetch("client", client_id, OAuthClientInformationFull)
        if client and all(str(u) in self.callbacks for u in client.redirect_uris):
            return client
        return None

    async def register_client(self, client_info):
        if not client_info.redirect_uris or any(str(u) not in self.callbacks for u in client_info.redirect_uris):
            raise RegistrationError("invalid_redirect_uri", "Callback is not on the owner's allowlist.")
        if client_info.token_endpoint_auth_method not in {"none", "client_secret_post", "client_secret_basic"}:
            raise RegistrationError("invalid_client_metadata", "Unsupported client authentication.")
        with self.db:
            self.db.execute("DELETE FROM records WHERE expiry<=?", (time.time(),))
            # Discard older inactive registrations before they can fill the database.
            self.db.execute("""DELETE FROM records WHERE key IN (
                SELECT key FROM records WHERE kind='client' AND client NOT IN
                (SELECT client FROM records WHERE kind IN ('code','refresh','access'))
                ORDER BY rowid DESC LIMIT -1 OFFSET 255)""")
            self.save("client", client_info.client_id, client_info, int(time.time()) + 365 * 86400)

    def prune(self):
        self.pending = {k: v for k, v in self.pending.items() if v[0] > time.monotonic()}

    async def authorize(self, client, params):
        self.prune()
        if len(self.pending) >= 128:
            raise AuthorizeError("temporarily_unavailable")
        if (params.resource not in (None, self.resource) or not params.redirect_uri_provided_explicitly
                or str(params.redirect_uri) not in self.callbacks
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", params.code_challenge)):
            raise AuthorizeError("invalid_request", "Invalid resource, callback or PKCE challenge.")
        if not set(params.scopes or []).issubset(self.scopes):
            raise AuthorizeError("invalid_scope")
        ticket = nonce()
        self.pending[ticket] = (time.monotonic() + 300, client, params)
        return self.origin + "/admin?consent=" + ticket

    def consent(self, ticket, approve):
        self.prune()
        row = self.pending.pop(ticket, None)
        if row is None:
            return None
        _, client, params = row
        redirect = str(params.redirect_uri)
        if not approve:
            return construct_redirect_uri(redirect, error="access_denied", state=params.state)
        code = AuthorizationCode(
            code=nonce(), client_id=client.client_id, scopes=params.scopes or ["icloud.read"],
            expires_at=int(time.time()) + 90, resource=self.resource, code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri, redirect_uri_provided_explicitly=True)
        with self.db:
            self.save("code", code.code, code, code.expires_at, nonce())
        return construct_redirect_uri(redirect, code=code.code, state=params.state)

    async def load_authorization_code(self, client, authorization_code):
        return self.fetch("code", authorization_code, AuthorizationCode)

    async def load_refresh_token(self, client, refresh_token):
        with self.db:
            used = self.db.execute("SELECT family FROM records WHERE kind='used' AND key=? AND client=?",
                                   (digest(refresh_token), client.client_id)).fetchone()
            if used:
                self.db.execute("DELETE FROM records WHERE family=?", used)
        return self.fetch("refresh", refresh_token, RefreshToken)

    async def load_access_token(self, token):
        item = self.fetch("access", token, AccessToken)
        if (item and item.resource == self.resource and set(item.scopes).issubset(self.scopes)
                and await self.get_client(item.client_id)):
            return item
        return None

    def issue(self, kind, client_id, key, scopes):
        now = int(time.time())
        if not set(scopes).issubset(self.scopes):
            raise TokenError("invalid_scope")
        with self.db:
            self.db.execute("DELETE FROM records WHERE expiry<=?", (now,))
            row = self.db.execute(
                "UPDATE records SET kind='used' WHERE kind=? AND key=? AND client=? RETURNING family",
                (kind, digest(key), client_id)).fetchone()
            if not row:
                raise TokenError("invalid_grant")
            family = row[0]
            self.db.execute("DELETE FROM records WHERE family=? AND kind='access'", (family,))
            # Keep only a digest for replay detection after a successful exchange.
            self.db.execute("UPDATE records SET data=X'' WHERE key=?", (digest(key),))
            info = dict(client_id=client_id, scopes=scopes, resource=self.resource)
            access = AccessToken(token=nonce(), expires_at=now + 900, **info)
            refresh = RefreshToken(token=nonce(), expires_at=now + 30 * 86400, **info)
            self.save("access", access.token, access, access.expires_at, family)
            self.save("refresh", refresh.token, refresh, refresh.expires_at, family)
        return OAuthToken(access_token=access.token, token_type="Bearer", expires_in=900,
                          refresh_token=refresh.token, scope=" ".join(scopes))

    async def exchange_authorization_code(self, client, authorization_code):
        return self.issue("code", client.client_id, authorization_code.code, authorization_code.scopes)

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        return self.issue("refresh", client.client_id, refresh_token.token, scopes)

    async def revoke_token(self, token):
        with self.db:
            self.db.execute("DELETE FROM records WHERE family IN (SELECT family FROM records WHERE key=?)",
                            (digest(token.token),))

    def clients(self):
        return self.db.execute("""SELECT DISTINCT client FROM records
            WHERE kind IN ('access','refresh','code') AND expiry>?""", (time.time(),)).fetchall()

    def disconnect(self, client_id):
        with self.db:
            self.db.execute("DELETE FROM records WHERE client=?", (client_id,))
        self.pending = {k: v for k, v in self.pending.items() if v[1].client_id != client_id}
