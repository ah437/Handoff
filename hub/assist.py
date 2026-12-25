"""Drafts a customer reply for a support ticket. A person always edits and sends it.

Without AI_API_KEY this uses a plain template. With a key, it sends only the redacted
diagnostics and the help article, never customer names or contact details.
"""
import json
import logging

import httpx

from . import config
from .support import ARTICLES

log = logging.getLogger("handoff.assist")
RULES = ("You draft replies for a support engineer to edit. Write to a non-technical customer in under 120 words. Say what happened, what we are doing, "
         "and what they need to do, if anything. Use only the facts given. If the cause is not in the facts, say we are still looking into it. "
         "Do not promise a time. Do not mention internal system names, endpoints or status codes. Return only the message.")


def template(ticket):
    d = ticket["diagnostics"]
    message = d.get("message", "")
    if "Missing in the CRM" in message:
        body = f"We've paused this customer's setup because some details are missing ({message.split(': ', 1)[1].lower()}). Once they're filled in on the account, choose Check again and the setup will carry on from where it stopped."
    elif "refused our login" in message:
        body = "One of the connected systems stopped accepting our sign-in, so new customers are waiting. Our team is updating the access. You don't need to do anything, and nothing has been lost."
    elif "unavailable" in message or "did not reply" in message:
        body = "One of the connected systems was unavailable, so this customer's setup stopped partway. Nothing was lost or duplicated. We're checking that the system is back, then we'll finish the setup."
    else:
        body = "We're looking into this now. Nothing was lost, and we'll update you as soon as we know the cause."
    return f"Hello,\n\nThanks for reporting this. {body}\n\nI'll keep this ticket open until it's sorted.\n"


def facts_for(ticket):
    d = ticket["diagnostics"]
    article = ARTICLES.get(ticket["article"])
    return {"problem": d.get("message"), "stopped_at": d.get("stopped_at"), "attempts": d.get("attempts"), "finished_steps": d.get("finished_steps"),
            "help_article": article["body"] if article else None}


def draft_reply(ticket):
    """Returns (text, source), where source is 'template' or 'ai'."""
    if not config.AI_API_KEY:
        return template(ticket), "template"
    try:
        r = httpx.post(config.AI_URL, timeout=20, headers={"x-api-key": config.AI_API_KEY, "anthropic-version": "2023-06-01"}, json={
            "model": config.AI_MODEL, "max_tokens": 400, "system": RULES,
            "messages": [{"role": "user", "content": json.dumps(facts_for(ticket))}]})
        r.raise_for_status()
        text = "".join(b["text"] for b in r.json()["content"] if b["type"] == "text").strip()
        if text:
            return text, "ai"
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning("AI draft failed (%s), using the template", type(e).__name__)
    return template(ticket), "template"
