from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class ServiceContract(models.Model):
    _name = "service.contract"
    _description = "Service Contract"
    _inherit = ["mail.thread"]
    _order = "date_end, name"

    name = fields.Char("Contract Number", required=True, copy=False)
    plan = fields.Char()
    partner_id = fields.Many2one("res.partner", "Customer", required=True, index=True, ondelete="restrict")
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    value = fields.Monetary("Yearly Value", tracking=True)
    date_start = fields.Date("Start", required=True)
    date_end = fields.Date("End")
    visits_per_year = fields.Integer("Visits a Year")
    state = fields.Selection([("active", "Active"), ("ended", "Ended"), ("cancelled", "Cancelled")], default="active", required=True, tracking=True)
    visit_ids = fields.One2many("service.visit", "contract_id", "Visits")
    next_visit = fields.Date(compute="_compute_next_visit", store=True)

    _name_unique = models.Constraint("UNIQUE(name)", "This contract number is already used.")
    _dates_in_order = models.Constraint("CHECK(date_end IS NULL OR date_end >= date_start)", "A contract can't end before it starts.")
    _visits_positive = models.Constraint("CHECK(visits_per_year >= 0)", "Visits a year can't be negative.")

    @api.depends("visit_ids.date", "visit_ids.state", "visit_ids.kind")
    def _compute_next_visit(self):
        for contract in self:
            contract.next_visit = min(contract.visit_ids.filtered(lambda v: v.state == "planned" and v.kind == "plan").mapped("date"), default=False)

    def action_renew(self):
        """One more year, counted from the old end date so the contract has no gap, unless it ended long ago."""
        today = fields.Date.context_today(self)
        for contract in self:
            start = contract.date_end if contract.date_end and contract.date_end > today - relativedelta(days=90) else today
            contract.write({"date_end": start + relativedelta(years=1), "state": "active"})
        self.plan_next_visit()

    def action_end(self):
        """The customer decided not to continue. Visits that were planned come off the calendar."""
        self.visit_ids.filtered(lambda v: v.state == "planned" and v.kind == "plan").unlink()
        self.write({"state": "ended"})

    def plan_next_visit(self, today=None):
        """Plan one visit for each active contract that has none coming up."""
        today = today or fields.Date.context_today(self)
        todo = self.filtered(lambda c: c.state == "active" and c.visits_per_year and not c.next_visit)
        visits = []
        for contract in todo:
            last = max(contract.visit_ids.filtered(lambda v: v.state == "done" and v.kind == "plan").mapped("date"), default=None)
            every = relativedelta(days=round(365 / contract.visits_per_year))
            date = max(last + every, today) if last else max(contract.date_start, today) + every
            if not contract.date_end or date <= contract.date_end:
                visits.append({"contract_id": contract.id, "date": date})
        return self.env["service.visit"].create(visits)


class ServiceVisit(models.Model):
    _name = "service.visit"
    _description = "Service Visit"
    _order = "date"

    contract_id = fields.Many2one("service.contract", required=True, index=True, ondelete="cascade")
    partner_id = fields.Many2one(related="contract_id.partner_id", store=True)
    date = fields.Date(required=True)
    kind = fields.Selection([("plan", "Planned maintenance"), ("call", "Service call")], default="plan", required=True, help="Service calls don't move the maintenance schedule.")
    technician_id = fields.Many2one("res.users")
    state = fields.Selection([("planned", "Planned"), ("done", "Done")], default="planned", required=True)
    notes = fields.Text()

    @api.depends("contract_id.name", "date")
    def _compute_display_name(self):
        for visit in self:
            visit.display_name = f"{visit.contract_id.name}, {visit.date}"

    def action_done(self):
        self.write({"state": "done"})
        self.contract_id.plan_next_visit()
