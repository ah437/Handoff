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
