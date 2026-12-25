"""Webhook signatures, single sign-on and what each role may do."""
import base64
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urlparse

import httpx
import jwt
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse

from . import config, db

MAX_AGE_SECONDS = 300


# ---- Webhooks ----

def sign(body: bytes, timestamp: str, secret: str) -> str:
    return hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


def verify_webhook(body: bytes, timestamp: str | None, signature: str | None):
    """Refuse calls that are unsigned, altered, or too old to trust."""
    if not timestamp or not signature:
        raise HTTPException(401, "Missing signature")
    try:
        age = abs(time.time() - int(timestamp))
    except ValueError:
        raise HTTPException(401, "Bad timestamp")
    expected = sign(body, timestamp, config.WEBHOOK_SECRET)
    # Some platforms can only produce base64, so accept either form of the same digest.
    as_base64 = base64.b64encode(bytes.fromhex(expected))
    given = signature.encode()
    if not (hmac.compare_digest(expected.encode(), given) or hmac.compare_digest(as_base64, given)):
        raise HTTPException(401, "Signature does not match")
    if age > MAX_AGE_SECONDS:
        raise HTTPException(401, "Signature is too old")


# ---- People ----

@dataclass
class Person:
    name: str
    role: str

    def can(self, permission):
        return permission in config.ROLES["permissions"].get(self.role, [])

    @property
    def team(self):
        return config.ROLES["team_names"].get(self.role, self.role)


class SignInNeeded(Exception):
    pass


def current_person(request: Request) -> Person | None:
    if "person" in request.session:
        return Person(**request.session["person"])
    header = request.headers.get("authorization", "")
    if header.startswith("Basic "):  # local account for scripts and for when single sign-on is down
        try:
            name, _, password = base64.b64decode(header[6:]).decode().partition(":")
        except ValueError:
            return None
        ok = secrets.compare_digest(name.encode(), config.CONSOLE_USER.encode()) & secrets.compare_digest(
            password.encode(), config.CONSOLE_PASSWORD.encode())
        if ok:
            return Person(name, "admin")
    return None


def allow(permission: str):
    """Dependency: the signed-in person, if their role has this permission."""

    def check(request: Request) -> Person:
        person = current_person(request)
        if not person:
            if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
                raise SignInNeeded()
            raise HTTPException(401, "Sign in first")
        # Browsers attach cookies by themselves, so check a form post came from our own pages.
        origin = request.headers.get("origin")
        if request.method == "POST" and origin and urlparse(origin).netloc != request.headers.get("host"):
            raise HTTPException(403, "Request came from another site")
        if not person.can(permission):
            raise HTTPException(403, f"The {person.team} role can't do this")
        return person

    return check


def record(person: Person, action: str, detail: str = ""):
    db.run("INSERT INTO activity (person, role, action, detail) VALUES (%s,%s,%s,%s)", (person.name, person.role, action, detail))


# ---- Single sign-on: OpenID Connect, authorization code flow with PKCE ----

_provider = {}


def provider():
    if not _provider:
        r = httpx.get(f"{config.OIDC_ISSUER}/.well-known/openid-configuration", timeout=10)
        r.raise_for_status()
        meta = r.json()
        if meta["issuer"] != config.OIDC_ISSUER:
            raise ValueError("Issuer does not match")
        _provider.update(meta, keys=jwt.PyJWKClient(meta["jwks_uri"]))
    return _provider


def start_sign_in(request: Request):
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    request.session["sign_in"] = {"state": state, "nonce": nonce, "verifier": verifier}
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return RedirectResponse(provider()["authorization_endpoint"] + "?" + urlencode({
        "response_type": "code", "client_id": config.OIDC_CLIENT_ID, "redirect_uri": str(request.url_for("sign_in_callback")),
        "scope": "openid profile groups", "state": state, "nonce": nonce,
        "code_challenge": challenge, "code_challenge_method": "S256"}), 303)


def finish_sign_in(request: Request, code: str, state: str) -> Person:
    saved = request.session.pop("sign_in", None)
    if not saved or not secrets.compare_digest(saved["state"], state):
        raise HTTPException(400, "This sign-in link is out of date. Start again.")
    p = provider()
    r = httpx.post(p["token_endpoint"], timeout=10, data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": str(request.url_for("sign_in_callback")),
        "client_id": config.OIDC_CLIENT_ID, "client_secret": config.OIDC_CLIENT_SECRET, "code_verifier": saved["verifier"]})
    if r.status_code != 200:
        raise HTTPException(401, "The identity provider refused the sign-in")
    token = r.json()["id_token"]
    try:
        claims = jwt.decode(token, p["keys"].get_signing_key_from_jwt(token).key, algorithms=["RS256"],
                            audience=config.OIDC_CLIENT_ID, issuer=config.OIDC_ISSUER, options={"require": ["exp", "iat", "sub"]})
    except jwt.PyJWTError:
        raise HTTPException(401, "The sign-in token is not valid")
    if claims.get("nonce") != saved["nonce"]:
        raise HTTPException(401, "The sign-in token is not for this request")
    mapping = config.ROLES["group_to_role"]
    role = next((mapping[g] for g in mapping if g in claims.get("groups", [])), None)
    if not role:
        raise HTTPException(403, "Your account isn't in a Handoff group. Ask IT to add you.")
    request.session.clear()
    request.session["person"] = {"name": claims.get("name", claims["sub"]), "role": role}
    return Person(**request.session["person"])
