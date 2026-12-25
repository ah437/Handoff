"""A very small OpenID Connect provider with invented people. It has no passwords and must never be used outside the sandbox."""
import base64
import hashlib
import json
import os
import secrets
import time
from html import escape
from urllib.parse import urlencode

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

BASE = os.getenv("SANDBOX_URL", "http://127.0.0.1:9000")
ISSUER, CLIENT, SECRET = f"{BASE}/idp", "handoff-console", "sandbox-oidc-secret"
HUBS = {os.getenv("HUB_URL", "http://127.0.0.1:8000") + "/auth/callback"}
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CODES = {}
PEOPLE = {
    "sam": ("Sam Rivera", "Solutions engineer (you)", ["handoff-admin"]), "priya": ("Priya Raman", "Billing Manager", ["handoff-billing"]),
    "tom": ("Tom Lindqvist", "Service Desk Manager", ["handoff-service"]), "marcus": ("Marcus Bell", "Sales Operations Lead", ["handoff-sales"]),
    "elise": ("Elise Caron", "IT Administrator", ["handoff-it"]), "dana": ("Dana Okafor", "VP Operations", ["handoff-exec"]),
    "alex": ("Alex Novak", "Marketing (no access)", ["marketing"])}
router = APIRouter(prefix="/idp")


@router.get("/.well-known/openid-configuration")
def discovery():
    return {"issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize", "token_endpoint": f"{ISSUER}/token", "jwks_uri": f"{ISSUER}/jwks",
            "response_types_supported": ["code"], "id_token_signing_alg_values_supported": ["RS256"], "code_challenge_methods_supported": ["S256"]}


@router.get("/jwks")
def jwks():
    return {"keys": [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key())), "kid": "sandbox", "use": "sig", "alg": "RS256"}]}


@router.get("/authorize")
def authorize(request: Request, client_id: str, redirect_uri: str, state: str, nonce: str, code_challenge: str, person: str = ""):
    if client_id != CLIENT or redirect_uri not in HUBS:
        return JSONResponse({"error": "invalid_request"}, 400)
    if person in PEOPLE:
        code = secrets.token_urlsafe(24)
        CODES[code] = dict(person=person, nonce=nonce, challenge=code_challenge, redirect_uri=redirect_uri, expires=time.time() + 60)
        return RedirectResponse(f"{redirect_uri}?{urlencode({'code': code, 'state': state})}", 303)
    q = dict(request.query_params)
    links = "".join(f'<a href="?{escape(urlencode({**q, "person": k}))}"><b>{n}</b><span>{t}</span></a>' for k, (n, t, _) in PEOPLE.items())
    return HTMLResponse(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Sandbox sign-in</title>
<style>body{{font:15px/1.5 Inter,system-ui,sans-serif;background:#f4f6f6;color:#17222b;margin:0;padding:48px 20px}}main{{max-width:440px;margin:auto}}h1{{font-size:22px;margin:0}}p{{color:#5a6872}}
a{{display:flex;justify-content:space-between;gap:12px;background:#fff;border:1px solid #d9dfe2;border-radius:8px;padding:12px 16px;margin:8px 0;color:inherit;text-decoration:none}}a:hover,a:focus-visible{{border-color:#0f4c5c;background:#e3eef0}}span{{color:#5a6872}}</style>
<main><h1>Sandbox sign-in</h1><p>Stands in for a company identity provider. Pick a person to see what their role can do.</p>{links}</main></html>""")


@router.post("/token")
async def token(request: Request):
    f = await request.form()
    c = CODES.pop(f.get("code", ""), None)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
    if (f.get("client_id"), f.get("client_secret")) != (CLIENT, SECRET):
        return JSONResponse({"error": "invalid_client"}, 401)
    if not c or c["expires"] < time.time() or c["challenge"] != challenge or c["redirect_uri"] != f.get("redirect_uri"):
        return JSONResponse({"error": "invalid_grant"}, 400)
    name, title, groups = PEOPLE[c["person"]]
    now = int(time.time())
    return {"token_type": "Bearer", "access_token": secrets.token_urlsafe(16), "id_token": jwt.encode(
        {"iss": ISSUER, "aud": CLIENT, "sub": c["person"], "name": name, "groups": groups, "nonce": c["nonce"], "iat": now, "exp": now + 300},
        KEY, algorithm="RS256", headers={"kid": "sandbox"})}
