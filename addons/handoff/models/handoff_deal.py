from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .. import engine
from ..engine import business_case, swing


class HandoffRequirement(models.Model):
    _name = "handoff.requirement"
    _description = "Customer Requirement"
    _order = "sequence, id"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char("What they need", required=True)
    said_by = fields.Char("Who asked")
    reason = fields.Char("Why it matters", help="In their words, if you can.")
    priority = fields.Selection([("must", "Must have"), ("should", "Should have"), ("later", "Later")], default="must", required=True)
    fit = fields.Selection([("yes", "Included"), ("setup", "Included, with setup"), ("extra", "Extra work"), ("no", "Not possible")], default="yes", required=True)
    how = fields.Char("How it's met")
    check = fields.Selection([
        ("rows", "Every row is accounted for"), ("money", "Contract money matches"), ("time", "The move is fast enough"), ("visits", "Every active contract has a visit planned"),
        ("renewals", "Contracts about to end are listed"), ("website", "A website request reaches the right customer"), ("old_numbers", "Old customer numbers still work")],
        "Proven by", help="Tried against their real data during a rehearsal. Leave empty if a person has to judge it.")
    target = fields.Float(help="Only for the time check: the most minutes the move may take.")
    result = fields.Selection([("passed", "Proven"), ("failed", "Not yet")], readonly=True, copy=False)
    evidence = fields.Char(readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._guard(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._guard(vals)
        if vals.keys() & {"check", "target"}:
            self.sudo()._forget()
        return super().write(vals)

    def _guard(self, vals):
        if not self.env.su and vals.keys() & {"result", "evidence"}:
            raise UserError(_("Results come from a rehearsal. They can't be typed in."))

    def _forget(self):
        super().write({"result": False, "evidence": False})


class HandoffInput(models.Model):
    _name = "handoff.input"
    _description = "Business Case Number"
    _order = "id"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    key = fields.Selection([(k, v[0]) for k, v in engine.INPUTS.items()], "Number", required=True)
    unit = fields.Char(compute="_compute_unit")
    low = fields.Float("Low guess", required=True)
    high = fields.Float("High guess", required=True)
    source = fields.Char("Where it came from", required=True, help="Who said it, or how it was measured. Write 'my guess' if it is one.")

    _once = models.Constraint("UNIQUE(project_id, key)", "This number is already in the list.")
    _order_ok = models.Constraint("CHECK(low >= 0 AND high >= low)", "The low guess can't be above the high one.")

    @api.depends("key")
    def _compute_unit(self):
        for line in self:
            line.unit = engine.INPUTS[line.key][1] if line.key else False


class HandoffMeasure(models.Model):
    _name = "handoff.measure"
    _description = "Success Measure"
    _order = "sequence, id"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char("What should change", required=True)
    before = fields.Char("Before", required=True, help="What the customer told you, or what their files showed.")
    target = fields.Float(required=True)
    check = fields.Selection([("on_time", "Maintenance visits done on time (%)"), ("lapsed", "Contracts that ended without a decision"), ("typed", "Website requests that became a booked visit (%)"),
                              ("people", "People who updated a contract, visit or request this week"), ("temporary", "Serial numbers still to be found")], "Measured by", required=True)
    value = fields.Float("Now", compute="_compute_value")
    detail = fields.Char(compute="_compute_value")
    met = fields.Boolean(compute="_compute_value")
    advice = fields.Char(compute="_compute_value", string="What to do next")

    LOWER_IS_BETTER = ("lapsed", "temporary")
    ADVICE = {
        "on_time": "Look at the overdue visits together. If they were done but not marked, that's a training gap. If they weren't done, it's a scheduling one.",
        "lapsed": "Call these customers this week, then choose Renew or End on each contract.",
        "typed": "Open Connected Systems and read what's wrong. Requests needing a quote are fine, refused ones aren't.",
        "people": "Ask who has gone back to the spreadsheet, and what they couldn't find here.",
        "temporary": "Add 'read the serial number' to the next visit at each of these sites.",
    }

    @api.depends("check", "target", "project_id.live_run_id")
    def _compute_value(self):
        today = fields.Date.context_today(self)
        for m in self:
            m.value, m.detail = getattr(m, f"_measure_{m.check}")(today) if m.check and m.project_id.live_run_id else (0, False)
            m.met = bool(m.detail) and (m.value <= m.target if m.check in self.LOWER_IS_BETTER else m.value >= m.target)
            m.advice = False if m.met or not m.detail else self.ADVICE[m.check]

    def _measure_on_time(self, today):
        visits = self.env["service.visit"].search([("contract_id", "in", self.project_id._moved("contract").ids), ("kind", "=", "plan"), ("date", "<=", today)])
        done = len(visits.filtered(lambda v: v.state == "done"))
        return (100 * done / len(visits) if visits else 0), _("%(done)s of %(all)s visits due so far", done=done, all=len(visits))

    def _measure_lapsed(self, today):
        late = self.project_id._moved("contract").filtered(lambda c: c.state == "active" and c.date_end and c.date_end < today)
        return len(late), (_("1 contract") if len(late) == 1 else _("%s contracts", len(late))) + (f": {', '.join(late[:3].mapped('name'))}" if late else "")

    def _measure_typed(self, today):
        requests = self.env["service.request"].search([("partner_id", "in", self.project_id._moved("customer").ids), ("state", "!=", "cancelled")])
        booked = len(requests.filtered(lambda r: r.state == "booked"))
        return (100 * booked / len(requests) if requests else 0), _("%(a)s of %(b)s requests. The rest needed a quote.", a=booked, b=len(requests))

    def _measure_people(self, today):
        since = fields.Datetime.now() - timedelta(days=7)
        people = set()
        for model in ("service.contract", "service.visit", "service.request"):
            rows = self.env[model]._read_group([("write_date", ">", since), ("write_uid", "not in", self.project_id._not_customer_staff())], ["write_uid"])
            people |= {user.id for user, in rows if user.active and not user.share}
        return len(people), _("1 person") if len(people) == 1 else _("%s people", len(people))

    def _measure_temporary(self, today):
        left = self.project_id._moved("equipment").filtered(lambda e: (e.serial_no or "").startswith("TEMP-"))
        return len(left), _("1 unit") if len(left) == 1 else _("%s units", len(left))


class HandoffProject(models.Model):
    _inherit = "handoff.project"

    requirement_ids = fields.One2many("handoff.requirement", "project_id", "Requirements", copy=True)
    input_ids = fields.One2many("handoff.input", "project_id", "Business Case", copy=True)
    measure_ids = fields.One2many("handoff.measure", "project_id", "Success Measures", copy=True)
    found = fields.Json(readonly=True, copy=False)
    found_html = fields.Html(compute="_compute_deal_html")
    case_html = fields.Html(compute="_compute_deal_html")
    proven = fields.Char("Proof of concept", compute="_compute_proven")
    share_proposal = fields.Boolean("Customer can see the proposal", tracking=True)
    simulated = fields.Boolean("Simulated activity", help="Shown on the results page so nobody mistakes demo data for a real customer.")

    @api.depends("requirement_ids.result", "requirement_ids.check")
    def _compute_proven(self):
        for p in self:
            tested = p.requirement_ids.filtered("check")
            p.proven = _("%(a)s of %(b)s proven with their data", a=len(tested.filtered(lambda r: r.result == "passed")), b=len(tested)) if tested else False

    @api.depends("found", "input_ids.low", "input_ids.high", "input_ids.key")
    def _compute_deal_html(self):
        for p in self:
            p.found_html = self.env["ir.qweb"]._render("handoff.findings_list", {"found": p.found, "money": p._money}) if p.found else False
            p.case_html = self.env["ir.qweb"]._render("handoff.case_table", {"c": p._case(), "money": p._money, "inputs": p.input_ids}) if p.input_ids else False

    def _money(self, amount):
        amount = int(Decimal(str(amount or 0)).quantize(Decimal(1), ROUND_HALF_UP))
        return f"{'-' if amount < 0 else ''}{self.env.company.currency_id.symbol}{abs(amount):,}"

    def _case(self):
        """None until every number is filled in."""
        inputs = {l.key: (l.low, l.high) for l in self.input_ids}
        try:
            cases = business_case(inputs)
        except ValueError as e:
            return {"missing": str(e)}
        return {**cases, "check_first": [engine.INPUTS[k][0] for k, _n in swing(inputs)[:2]]}

    def _moved(self, entity):
        links = self.link_ids.filtered(lambda l: l.entity == entity)
        return self.env[links[:1].res_model or {"customer": "res.partner", "equipment": "maintenance.equipment", "contract": "service.contract"}[entity]].browse(links.mapped("res_id")).exists()

    def action_open_proposal(self):
        self.ensure_one()
        self.share_proposal = True
        return {"type": "ir.actions.act_url", "url": self.get_portal_url(suffix="/proposal"), "target": "new"}

    def action_open_results(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": self.get_portal_url(suffix="/results"), "target": "new"}

    # ---- Proof of concept: tried while their data is loaded, before the rehearsal is rewound ----

    def _prove(self, plan, checks, seconds):
        """Returns {requirement id: (passed, evidence)}. Runs inside the rehearsal, so nothing it does is kept."""
        out = {}
        for r in self.requirement_ids.filtered("check"):
            out[r.id] = getattr(self, f"_prove_{r.check}")(r, plan, checks, seconds)
        return out

    def _prove_rows(self, r, plan, checks, seconds):
        c = checks[0]
        return c["passed"], f"{c['expected']}: {c['actual']}"

    def _prove_money(self, r, plan, checks, seconds):
        name = _("Yearly contract value")
        c = next((c for c in checks if c["name"] == name), None)
        return (c["passed"], _("%s in contracts, the same as in the file", c["actual"])) if c else (False, _("There is no contract file."))

    def _prove_time(self, r, plan, checks, seconds):
        return seconds <= r.target * 60, _("Took %(s)s seconds. The limit is %(m)s minutes", s=round(seconds, 1), m=round(r.target))

    def _prove_visits(self, r, plan, checks, seconds):
        due = self._moved("contract").filtered(lambda c: c.state == "active" and c.visits_per_year)
        missing = due.filtered(lambda c: not c.next_visit)
        # A contract that ends before its next visit isn't a miss. It's a renewal to talk about.
        ending = missing.filtered(lambda c: c.date_end and max(c.date_start, self.go_live_date) + timedelta(days=round(365 / c.visits_per_year)) > c.date_end)
        return bool(due) and missing == ending, _("%(a)s of %(b)s have a visit. The other %(c)s end before their next one is due", a=len(due - missing), b=len(due), c=len(ending))

    def _prove_renewals(self, r, plan, checks, seconds):
        soon = self.go_live_date + timedelta(days=engine.SOON)
        listed = self.env["service.contract"].search([("id", "in", self._moved("contract").ids), ("state", "=", "active"), ("date_end", ">=", self.go_live_date), ("date_end", "<=", soon)])
        want = {c.key for c in plan.records.get("contract", []) if c.data["status"] == "active" and c.data["end"] and self.go_live_date <= c.data["end"] <= soon}
        return set(listed.mapped("name")) == want, _("%(n)s contracts worth %(v)s a year end within %(d)s days", n=len(listed), v=self._money(sum(listed.mapped("value"))), d=engine.SOON)

    def _try_request(self, number):
        """What the website would send, minus the network. The signature has its own tests."""
        connection = self.env["service.connection"].sudo().create({"name": "Proof of concept"})
        _status, out = self.env["service.request"].sudo()._receive(connection, {"id": "poc", "customer": number, "summary": "Proof of concept", "urgency": "urgent"})
        return out

    def _prove_website(self, r, plan, checks, seconds):
        today = fields.Date.context_today(self)
        contract = self._moved("contract").filtered(lambda c: c.state == "active" and c.date_start <= today and (not c.date_end or c.date_end >= today))[:1]
        if not contract:
            return False, _("No active contract to try it with.")
        out = self._try_request(contract.partner_id.ref)
        return out["customer"]["name"] == contract.partner_id.name and out["covered_by"] in contract.partner_id.service_contract_ids.mapped("name"), _("A request for %(c)s was booked for %(d)s under %(k)s", c=out["customer"]["name"], d=out["visit_date"], k=out["covered_by"])

    def _prove_old_numbers(self, r, plan, checks, seconds):
        merged = [(old, c.key) for c in plan.records["customer"] for old in (c.data.get("former") or "").split(", ") if old]
        if not merged:
            return True, _("No customers were merged, so every number stays the same.")
        wrong = [old for old, new in merged if self._try_request(old)["customer"]["number"] != new]
        return not wrong, _("All %(n)s old numbers lead to the right customer, like %(a)s to %(b)s", n=len(merged), a=merged[0][0], b=merged[0][1]) if not wrong else _("%s went to the wrong customer", ", ".join(wrong))

    # ---- After go-live ----

    def _next_steps(self):
        return [m for m in self.measure_ids if m.advice]
