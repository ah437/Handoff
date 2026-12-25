"""Webhook signatures and console login."""
import hashlib
import hmac
import secrets
import time
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from . import config

MAX_AGE_SECONDS = 300
basic = HTTPBasic()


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
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        raise HTTPException(401, "Signature does not match")
    if age > MAX_AGE_SECONDS:
        raise HTTPException(401, "Signature is too old")


def console_user(request: Request, creds: HTTPBasicCredentials = Depends(basic)) -> str:
    ok_user = secrets.compare_digest(creds.username.encode(), config.CONSOLE_USER.encode())
    ok_pass = secrets.compare_digest(creds.password.encode(), config.CONSOLE_PASSWORD.encode())
    if not (ok_user and ok_pass):
        raise HTTPException(401, "Wrong login", headers={"WWW-Authenticate": "Basic"})
    # Browsers resend basic logins by themselves, so check a form post came from our own pages.
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            raise HTTPException(403, "Request came from another site")
    return creds.username
