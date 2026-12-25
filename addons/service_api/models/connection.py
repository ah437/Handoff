import hashlib
import hmac
import json
import secrets
import time
from collections import Counter
from datetime import timedelta

from odoo import _, api, fields, models

CLOCK_LIMIT = 300       # seconds a request's timestamp may be off
OVERLAP = 24            # hours an old key keeps working after it's replaced
KEEP_DAYS = 30


class Refused(Exception):
    """A request we won't accept. Says what's wrong and what the caller should do about it."""

    def __init__(self, status, code, message, fix):
        super().__init__(message)
        self.status, self.code, self.message, self.fix = status, code, message, fix


def sign(key, timestamp, body):
    return hmac.new(key.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()


class ServiceConnection(models.Model):
    _name = "service.connection"
    _description = "Connected System"

    name = fields.Char(required=True, help="Which system this is, like the customer's website.")
    code = fields.Char("Connection ID", required=True, copy=False, default=lambda self: secrets.token_hex(6), help="Not secret. Sent with every request.")
    key = fields.Char("Signing Key", copy=False, default=lambda self: secrets.token_urlsafe(32), groups="base.group_system")
    old_key = fields.Char(copy=False, groups="base.group_system")
    key_changed = fields.Datetime(copy=False, readonly=True)
    active = fields.Boolean(default=True)
    paused = fields.Boolean(help="Refuse everything until this is turned off.")
    call_ids = fields.One2many("service.call", "connection_id", "Calls")
    last_ok = fields.Datetime(compute="_compute_health")
    health = fields.Selection([("new", "No calls yet"), ("good", "Working"), ("bad", "Needs a look")], compute="_compute_health")
    diagnosis = fields.Html(compute="_compute_health")

    _code_unique = models.Constraint("UNIQUE(code)", "Another connection has this ID.")

    # ---- Who is calling ----

    @api.model
    def _find(self, code):
        if not code:
            raise Refused(401, "missing_header", "There is no X-Connection header.", "Send X-Connection, X-Timestamp and X-Signature with every request.")
        found = self.search([("code", "=", code)], limit=1)
        if not found:
            raise Refused(401, "unknown_connection", "No connection has this ID.", "Check X-Connection against the ID on the connection's page.")
        return found

    def _check_signature(self, timestamp, signature, body, note):
        self.ensure_one()
        if not timestamp or not signature:
            raise Refused(401, "missing_header", "X-Timestamp or X-Signature is missing.", "Send X-Connection, X-Timestamp and X-Signature with every request.")
        if not timestamp.isascii() or not timestamp.isdigit() or len(timestamp) > 12:
            raise Refused(401, "bad_timestamp", "X-Timestamp isn't a time in seconds.", "Send whole seconds since 1970, like 1798761600. JavaScript's Date.now() gives milliseconds, so divide it by 1000.")
        note["clock_off"] = off = int(timestamp) - int(time.time())
        good = hmac.compare_digest(sign(self.key, timestamp, body), signature.lower()) if signature.isascii() else False
        old = bool(self.old_key and signature.isascii()) and hmac.compare_digest(sign(self.old_key, timestamp, body), signature.lower())
        if old and not good and fields.Datetime.now() < self.key_changed + timedelta(hours=OVERLAP):
            good = True
        elif old and not good:
            raise Refused(401, "old_key", "This was signed with a key that has been replaced.", "Put the new key from the connection's page into the calling system.")
        if not good:
            raise Refused(401, "bad_signature", "The signature doesn't match.", "Sign the timestamp, a dot and the exact bytes of the body with the key. Don't change the body after signing.")
        if abs(off) > CLOCK_LIMIT:
            raise Refused(401, "clock", f"The timestamp is {abs(off)} seconds {'ahead of' if off > 0 else 'behind'} our clock. The limit is {CLOCK_LIMIT}.", "Fix the clock on the calling server.")
        if self.paused:
            raise Refused(403, "paused", "This connection is paused.", "Ask the person who looks after it here.")

    def action_new_key(self):
        """The old key keeps working for a day so nobody has to change two systems at the same moment."""
        for c in self:
            c.write({"old_key": c.key, "key": secrets.token_urlsafe(32), "key_changed": fields.Datetime.now()})

    # ---- What they sent ----

    def _receive(self, body):
        try:
            data = json.loads(body)
            assert isinstance(data, dict)
        except (ValueError, AssertionError, RecursionError):
            raise Refused(400, "bad_json", "The body isn't a JSON object.", "Send Content-Type: application/json and one object.") from None
        return self.env["service.request"]._receive(self, data)

    def _look_up(self, external_id):
        found = self.env["service.request"].search([("connection_id", "=", self.id), ("external_id", "=", external_id)], limit=1)
        if not found:
            raise Refused(404, "not_found", "No request with this ID came from this connection.", "Use the id you sent when it was created.")
        return 200, found._as_json()

    # ---- What's wrong ----

    @api.depends("call_ids")
    def _compute_health(self):
        for c in self:
            found = c._diagnose()
            c.last_ok = self.env["service.call"].search([("connection_id", "=", c.id), ("status", "<", 300)], order="id desc", limit=1).came_at
            c.health = "bad" if found else "good" if c.last_ok else "new"
            c.diagnosis = self.env["ir.qweb"]._render("service_api.diagnosis", {"found": found, "last_ok": c.last_ok})

    def _diagnose(self, hours=24):
        """Read the call log like a support engineer would: group the failures, name the likely cause, and say who has to act.

        Returns [{what, why, who, next, evidence}], the most common problem first.
        """
        self.ensure_one()
        calls = self.env["service.call"].search([("connection_id", "=", self.id), ("came_at", ">", fields.Datetime.now() - timedelta(hours=hours))], order="id")
        last_ok = max(calls.filtered(lambda k: k.status < 300).mapped("id"), default=0)
        out = []
        for code, n in Counter(k.code for k in calls if k.status >= 400).most_common():
            group = calls.filtered(lambda k, code=code: k.code == code)
            between = calls.filtered(lambda k, group=group: k.status < 300 and group[0].id < k.id < group[-1].id)
            if code in KEY_PROBLEMS and last_ok > group[-1].id and not between:
                continue        # it failed, then it worked, and it has worked since
            why, who, step = CAUSES.get(code, (_("The caller sent something the API doesn't accept."), _("Customer"), _("Open the call and read the answer.")))
            detail = ""
            if code == "clock":
                off = sorted(group.mapped("clock_off"))[len(group) // 2]
                detail = _(" Their clock is about %(m)s minutes %(way)s.", m=round(abs(off) / 60, 1), way=_("fast") if off > 0 else _("slow"))
            if code == "bad_signature" and between:
                step = _("Turn the body into bytes once, then sign and send those same bytes.")
                detail = _(" Other calls signed with the same key were accepted, so the key is right.")
                if all(k.has_accents for k in group) and not any(k.has_accents for k in between):
                    detail += _(" Every refused call has an accented letter in it and none of the accepted ones do. The body is probably encoded differently after it's signed.")
            out.append({"code": code, "what": _("%(n)s calls refused: %(code)s", n=n, code=code.replace("_", " ")), "why": why + detail, "who": who, "next": step,
                        "evidence": _("Call %(first)s to call %(last)s", first=group[0].id, last=group[-1].id) if n > 1 else _("Call %s", group.id)})
        # The same content under several IDs a moment apart is a form that makes a new ID for each retry.
        repeats = []
        accepted = calls.filtered(lambda k: k.method == "POST" and k.status == 201 and k.content_hash)
        for same in accepted.grouped("content_hash").values():
            if len(same) > 1 and (same[-1].came_at - same[0].came_at) < timedelta(minutes=10):
                repeats += same.ids
        if repeats:
            out.append({"code": "repeats", "what": _("%s accepted calls have the same content under different IDs", len(repeats)), "why": _("The caller makes a new id each time it retries, so we can't tell it's the same request."),
                        "who": _("Customer"), "next": _("Make the id once, when the form is submitted, and send the same one on every retry. Then cancel the extra visits."), "evidence": _("Calls %s", ", ".join(map(str, repeats[:8])))})
        return out


KEY_PROBLEMS = {"missing_header", "bad_timestamp", "bad_signature", "old_key", "clock", "paused"}
CAUSES = {
    "missing_header": ("A header is missing. A proxy may be removing it.", "Customer", "Compare the headers they send with the API guide."),
    "bad_timestamp": ("The timestamp is in the wrong format, usually milliseconds instead of seconds.", "Customer", "Divide the time by 1000 and round down."),
    "bad_signature": ("They have the wrong key, or something changes the body after it's signed.", "Customer", "Sign the example in the API guide with their code. If that matches, the key is wrong. If not, the code is."),
    "old_key": ("The key was replaced here, and their system still has the old one.", "Both", "Send them the new key in a safe way, not by email."),
    "clock": ("The clock on their server is wrong.", "Customer", "Have them turn on automatic time (NTP)."),
    "paused": ("Someone here paused this connection.", "Us", "Find out who paused it and why before turning it back on."),
    "bad_json": ("The body isn't valid JSON.", "Customer", "Open the call and look at the body."),
    "missing_field": ("A required field is empty.", "Customer", "Make that field required on their form."),
    "unknown_customer": ("The customer number isn't in the system.", "Both", "Search for the phone number. It may be a new customer, or a typing mistake."),
    "id_reused": ("They used one id for two different requests.", "Customer", "Make a new id for each new request."),
}


class ServiceCall(models.Model):
    _name = "service.call"
    _description = "API Call"
    _order = "id desc"

    connection_id = fields.Many2one("service.connection", "Connection", index=True, ondelete="cascade")
    came_at = fields.Datetime("Time", required=True, index=True)
    method = fields.Char()
    path = fields.Char()
    status = fields.Integer()
    code = fields.Char("Result", index=True)
    body = fields.Text("They sent")
    answer = fields.Text("We answered")
    ms = fields.Integer("Took (ms)")
    clock_off = fields.Integer("Clock difference (s)")
    content_hash = fields.Char(help="The body without its id, so the same request under two ids can be spotted.")

    @property
    def has_accents(self):
        """Escaped letters count too, because one side may escape them and the other not."""
        return not (self.body or "").isascii() or "\\u0" in (self.body or "")

    @api.model
    def _fingerprint(self, body):
        try:
            data = json.loads(body)
            data.pop("id", None)
            return {"content_hash": hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]}
        except (ValueError, AttributeError, TypeError, RecursionError):
            return {}

    @api.autovacuum
    def _gc_calls(self):
        """The log holds names and phone numbers, so it isn't kept longer than it's useful."""
        self.search([("came_at", "<", fields.Datetime.now() - timedelta(days=KEEP_DAYS))]).unlink()
