from datetime import timedelta

from odoo import api, fields, models
from odoo.tools.sql import escape_psql

from .connection import Refused

DAYS = {"urgent": 1, "routine": 5}


class ServiceRequest(models.Model):
    _name = "service.request"
    _description = "Service Request"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char("Number", required=True, readonly=True)
    connection_id = fields.Many2one("service.connection", "Came From", readonly=True, ondelete="restrict")
    external_id = fields.Char("Their ID", readonly=True)
    partner_id = fields.Many2one("res.partner", "Customer", required=True, readonly=True, index=True, ondelete="restrict")
    equipment_id = fields.Many2one("maintenance.equipment", readonly=True, ondelete="set null")
    contract_id = fields.Many2one("service.contract", readonly=True, ondelete="set null")
    summary = fields.Text(readonly=True)
    phone = fields.Char(readonly=True)
    urgency = fields.Selection([("urgent", "Urgent"), ("routine", "Routine")], default="routine", required=True)
    visit_id = fields.Many2one("service.visit", readonly=True, ondelete="set null")
    state = fields.Selection([("booked", "Visit booked"), ("quote", "Needs a quote"), ("cancelled", "Cancelled")], required=True)
    note = fields.Char(readonly=True)

    _once = models.Constraint("UNIQUE(connection_id, external_id)", "This request was already received.")

    @api.model
    def _receive(self, connection, data):
        text = {k: str(data.get(k) or "").strip() for k in ("id", "customer", "phone", "equipment", "summary", "urgency")}
        for k in ("id", "customer", "summary"):
            if not text[k]:
                raise Refused(422, "missing_field", f"'{k}' is empty.", "Send at least id, customer and summary.")
        if len(text["id"]) > 80 or len(text["summary"]) > 2000:
            raise Refused(422, "too_long", "id can have 80 characters and summary 2,000.", "Shorten it and send it again.")
        if text["urgency"] not in ("", "urgent", "routine"):
            raise Refused(422, "bad_urgency", f"'{text['urgency']}' isn't an urgency.", "Send urgent or routine.")
        before = self.search([("connection_id", "=", connection.id), ("external_id", "=", text["id"])], limit=1)
        if before:
            if (before.summary, before.phone or "") != (text["summary"], text["phone"]):
                raise Refused(409, "id_reused", f"'{text['id']}' was already used for a different request, {before.name}.", "Make a new id for each new request.")
            return 200, {**before._as_json(), "repeat": True}
        partner, note = self._customer(text["customer"])
        equipment = self.env["maintenance.equipment"].search([("serial_no", "=", text["equipment"]), ("customer_id", "=", partner.id)], limit=1) if text["equipment"] else self.env["maintenance.equipment"]
        if text["equipment"] and not equipment:
            note = " ".join(filter(None, [note, f"Serial {text['equipment']} isn't on this customer's list."]))
        today = fields.Date.context_today(self)
        contract = partner.service_contract_ids.filtered(lambda c: c.state == "active" and c.date_start <= today and (not c.date_end or c.date_end >= today))[:1]
        urgency = text["urgency"] or "routine"
        visit = self.env["service.visit"].create({"contract_id": contract.id, "date": today + timedelta(days=DAYS[urgency]), "kind": "call", "notes": text["summary"]}) if contract else self.env["service.visit"]
        if not contract:
            last = partner.service_contract_ids.sorted("date_end")[-1:]
            note = " ".join(filter(None, [note, f"Contract {last.name} ended {last.date_end}." if last.date_end and last.date_end < today else "No active contract."]))
        new = self.create({"name": "New", "connection_id": connection.id, "external_id": text["id"], "partner_id": partner.id, "equipment_id": equipment.id, "contract_id": contract.id,
                           "summary": text["summary"], "phone": text["phone"], "urgency": urgency, "visit_id": visit.id, "state": "booked" if contract else "quote", "note": note})
        new.name = f"SR-{new.id:05}"
        return 201, new._as_json()

    @api.model
    def _customer(self, number):
        Partner = self.env["res.partner"]
        found = Partner.search([("ref", "=ilike", escape_psql(number)), ("is_company", "=", True)], limit=2)
        if len(found) == 1:
            return found, ""
        for p in Partner.search([("former_refs", "ilike", escape_psql(number))]) if len(number) > 2 else Partner:
            if number.upper() in [x.strip().upper() for x in p.former_refs.split(",")]:
                return p, f"{number} is an old number. It was merged into {p.ref}."
        raise Refused(422, "unknown_customer", f"No customer has the number '{number}'.", "Check the number, or leave the request to the office if this is a new customer.")

    def _as_json(self):
        self.ensure_one()
        return {"request": self.name, "id": self.external_id, "customer": {"number": self.partner_id.ref, "name": self.partner_id.name}, "status": self.state, "covered_by": self.contract_id.name or None,
                "visit_date": str(self.visit_id.date) if self.visit_id else None, "note": self.note or None}

    def action_cancel(self):
        """Takes the visit off the calendar too, unless it's been done."""
        for r in self.filtered(lambda r: r.visit_id.state != "done"):
            r.visit_id.unlink()
            r.state = "cancelled"
