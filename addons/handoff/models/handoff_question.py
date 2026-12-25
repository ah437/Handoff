from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..engine import values

KINDS = [("date", "Dates"), ("duplicate", "Duplicates"), ("owner", "Wrong customer"), ("same", "Used twice"), ("missing", "Missing"), ("damaged", "Damaged"), ("span", "Dates switched"), ("value", "Meaning"), ("scope", "What to bring")]


class HandoffQuestion(models.Model):
    _name = "handoff.question"
    _description = "Question for the Customer"
    _order = "answered, rows desc, id"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    key = fields.Char(required=True, readonly=True)
    kind = fields.Selection(KINDS, readonly=True)
    name = fields.Char("Question", required=True, readonly=True)
    options = fields.Json(readonly=True)
    examples = fields.Json(readonly=True)
    free = fields.Char(readonly=True)
    rows = fields.Integer("Rows affected", readonly=True)
    answer = fields.Char("Raw answer", readonly=True)
    answer_text = fields.Char("Answer", compute="_compute_answer_text")
    answered = fields.Boolean(compute="_compute_answered", store=True)
    answered_by = fields.Char(readonly=True)
    answered_on = fields.Datetime(readonly=True)
    current = fields.Boolean(default=True, help="Off when a newer file no longer raises this question. The answer is kept in case it comes back.")
    choice = fields.Char(string="Your answer", store=False, compute="_compute_choice", inverse="_inverse_choice")
    choices = fields.Char("Possible answers", compute="_compute_choices")

    _key_unique = models.Constraint("UNIQUE(project_id, key)", "This question is already on the list.")

    @api.depends("answer")
    def _compute_answered(self):
        for q in self:
            q.answered = bool(q.answer)

    @api.depends("answer", "options")
    def _compute_answer_text(self):
        for q in self:
            q.answer_text = dict(map(tuple, q.options or [])).get(q.answer, q.answer) if q.answer else False

    @api.depends("options")
    def _compute_choices(self):
        for q in self:
            q.choices = "  |  ".join(f"{v}: {label}" for v, label in q.options or [])

    @api.depends("answer")
    def _compute_choice(self):
        for q in self:
            q.choice = q.answer

    def _inverse_choice(self):
        for q in self:
            q._answer(q.choice, self.env.user.name)

    def _answer(self, value, who):
        """Checks the answer makes sense before keeping it."""
        self.ensure_one()
        value = (value or "").strip()[:200]
        if self.project_id.live_run_id and self.answer:  # a newer file can still raise new questions
            raise UserError(_("This customer is already live, so earlier answers can't change."))
        if not value:
            self.write({"answer": False, "answered_by": False, "answered_on": False})
            return
        if value not in [o[0] for o in self.options or []]:
            ok = {"money": lambda v: values.money(v) is not None, "text": lambda v: len(v) > 1, "customer": self.project_id._is_customer_ref,
                  "date": lambda v: (values.date_parts(v) or [""])[0] == "sure"}.get(self.free)
            hint = {"money": _("Type an amount, like 1200."), "date": _("Type a date as 2026-03-31."), "customer": _("Type a customer number from your list."), "text": _("Type at least two letters.")}
            if not ok or not ok(value):
                raise UserError(hint.get(self.free, _("Choose one of the answers.")))
        self.write({"answer": value, "answered_by": who, "answered_on": fields.Datetime.now()})


class HandoffFix(models.Model):
    _name = "handoff.fix"
    _description = "Automatic Fix"
    _order = "count desc"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    name = fields.Char("What was tidied")
    count = fields.Integer("Values")
    example = fields.Char()
