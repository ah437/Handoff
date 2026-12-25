from odoo import fields, models


class HandoffRun(models.Model):
    _name = "handoff.run"
    _description = "Rehearsal or Go-live"
    _order = "id desc"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    kind = fields.Selection([("rehearsal", "Rehearsal"), ("live", "Go-live"), ("undo", "Undo")], required=True)
    name = fields.Char(compute="_compute_name")
    fingerprint = fields.Char(help="Changes if anything that would be loaded changes.")
    seconds = fields.Float(digits=(8, 1))
    passed = fields.Boolean()
    line_ids = fields.One2many("handoff.run.line", "run_id")
    check_ids = fields.One2many("handoff.run.check", "run_id")
    created = fields.Integer()
    updated = fields.Integer()
    kept = fields.Integer("Kept someone's edit")
    failed = fields.Integer()

    def _compute_name(self):
        labels = dict(self._fields["kind"].selection)
        for run in self:
            when = fields.Datetime.context_timestamp(run, run.create_date) if run.create_date else ""
            run.name = f"{labels[run.kind]}, {when:%b %d %H:%M}" if when else labels[run.kind]


class HandoffRunLine(models.Model):
    _name = "handoff.run.line"
    _description = "Something Worth Reading"

    run_id = fields.Many2one("handoff.run", required=True, index=True, ondelete="cascade")
    result = fields.Selection([("failed", "Failed"), ("kept", "Kept an edit"), ("gone", "Deleted by someone"), ("missing", "No longer in the files")], required=True)
    name = fields.Char("Record")
    message = fields.Char()


class HandoffRunCheck(models.Model):
    _name = "handoff.run.check"
    _description = "Check"
    _order = "id"

    run_id = fields.Many2one("handoff.run", required=True, index=True, ondelete="cascade")
    name = fields.Char()
    expected = fields.Char("From the files")
    actual = fields.Char("In Odoo")
    passed = fields.Boolean()


class HandoffLink(models.Model):
    """Which Odoo record came from which row, and exactly what was loaded into it."""
    _name = "handoff.link"
    _description = "Moved Record"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    entity = fields.Selection([("customer", "Customer"), ("contact", "Contact person"), ("equipment", "Equipment"), ("contract", "Service contract")], required=True)
    key = fields.Char("Number in the files", required=True)
    res_model = fields.Char(required=True)
    res_id = fields.Many2oneReference("Record", model_field="res_model", required=True)
    loaded = fields.Json()

    _key_unique = models.Constraint("UNIQUE(project_id, entity, key)", "This record was already moved.")

    def action_open(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": self.res_model, "res_id": self.res_id, "view_mode": "form"}
