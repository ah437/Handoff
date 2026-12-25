"""Settings come from environment variables so no secret lives in the code."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = json.loads((ROOT / "config" / "rules.json").read_text())
SANDBOX = os.getenv("SANDBOX_URL", "http://127.0.0.1:9000")


def env(name, default=None):
    value = os.getenv(name, default)
    if value is None:
        raise RuntimeError(f"Missing setting {name}. See .env.example.")
    return value


DATABASE_URL = env("DATABASE_URL", "postgresql://handoff:handoff@127.0.0.1:5432/handoff")

CRM_URL = env("CRM_URL", f"{SANDBOX}/crm")
CRM_CLIENT_ID = env("CRM_CLIENT_ID", "sandbox-crm-client")
CRM_CLIENT_SECRET = env("CRM_CLIENT_SECRET", "sandbox-crm-secret")
CRM_API_VERSION = env("CRM_API_VERSION", "v62.0")

DESK_URL = env("DESK_URL", f"{SANDBOX}/servicedesk")
DESK_CLIENT_ID = env("DESK_CLIENT_ID", "sandbox-desk-client")
DESK_CLIENT_SECRET = env("DESK_CLIENT_SECRET", "sandbox-desk-secret")

BILLING_URL = env("BILLING_URL", f"{SANDBOX}/billing")
BILLING_API_KEY = env("BILLING_API_KEY", "sandbox-billing-key")

WEBHOOK_SECRET = env("WEBHOOK_SECRET", "sandbox-webhook-secret")
CONSOLE_USER = env("CONSOLE_USER", "admin")
CONSOLE_PASSWORD = env("CONSOLE_PASSWORD", "handoff-demo")

# First wait before a retry. It doubles each time. Tests use a tiny value.
RETRY_BASE_SECONDS = float(env("RETRY_BASE_SECONDS", "5"))
WORKER_POLL_SECONDS = float(env("WORKER_POLL_SECONDS", "0.3"))

# Single sign-on. Any OpenID Connect provider works; the sandbox includes a small one.
OIDC_ISSUER = env("OIDC_ISSUER", f"{SANDBOX}/idp")
OIDC_CLIENT_ID = env("OIDC_CLIENT_ID", "handoff-console")
OIDC_CLIENT_SECRET = env("OIDC_CLIENT_SECRET", "sandbox-oidc-secret")
SESSION_SECRET = env("SESSION_SECRET", "sandbox-session-secret")
HTTPS_ONLY = env("HTTPS_ONLY", "false").lower() == "true"
ROLES = json.loads((ROOT / "config" / "roles.json").read_text())
HEALTH = json.loads((ROOT / "config" / "health.json").read_text())
BUSINESS = json.loads((ROOT / "config" / "business_case.json").read_text())

# Optional writing help for support replies. Off unless a key is set.
AI_API_KEY = env("AI_API_KEY", "")
AI_URL = env("AI_URL", "https://api.anthropic.com/v1/messages")
AI_MODEL = env("AI_MODEL", "claude-haiku-5-5")

IS_SANDBOX = CRM_URL.startswith(SANDBOX)
