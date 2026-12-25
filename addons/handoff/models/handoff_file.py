import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .. import engine


class HandoffFile(models.Model):
    _name = "handoff.file"
    _description = "Customer File"
    _order = "sequence, id desc"

    project_id = fields.Many2one("handoff.project", required=True, index=True, ondelete="cascade")
    name = fields.Char("File", required=True)
    data = fields.Binary(required=True, attachment=True)
    entity = fields.Selection(list(engine.ENTITIES.items()), "What's in it", required=True)
    sequence = fields.Integer(compute="_compute_sequence", store=True)
    rows = fields.Integer(readonly=True)
    notes = fields.Text(readonly=True)
    changes = fields.Char("Since the last version", readonly=True)
    active = fields.Boolean(default=True)
    column_ids = fields.One2many("handoff.column", "file_id")
    unsure = fields.Integer("Columns to check", compute="_compute_unsure")

    @api.depends("entity")
    def _compute_sequence(self):
        order = list(engine.ENTITIES)
        for f in self:
            f.sequence = order.index(f.entity) if f.entity else 9

    @api.depends("column_ids.confidence", "column_ids.checked", "column_ids.field")
    def _compute_unsure(self):
        for f in self:
            f.unsure = len(f.column_ids.filtered(lambda c: c.field and c.confidence < 80 and not c.checked))

    @api.model
    def _open_table(self, name, raw):
        try:
            return engine.read(name, raw)
        except engine.ReadError as e:
            raise UserError(f"{name}: {e}") from e

    def _parsed(self):
        self.ensure_one()
        return self._open_table(self.name, base64.b64decode(self.data))

    @api.model_create_multi
    def create(self, vals_list):
        files = self.browse()
        for vals in vals_list:
            table = self._open_table(vals["name"], base64.b64decode(vals["data"]))
            entity = vals.get("entity") or engine.guess_entity(table)
            old = self.search([("project_id", "=", vals["project_id"]), ("entity", "=", entity)])
            vals = {**vals, "entity": entity, "rows": len(table.rows), "notes": "\n".join(table.notes)}
            new = super().create([vals])
            new._add_columns(table, old)
            if old:
                new.changes = new._compare(old[0])
                old.active = False
            files += new
        return files

    def _add_columns(self, table, old):
        """Reuse the column choices from the last version of this file, and guess the rest."""
        before = {c.name: c for c in old[:1].column_ids}
        guess = engine.suggest_columns(self.entity, table)
        rows = []
        for i, header in enumerate(table.headers):
            sample = ", ".join(list(dict.fromkeys(v for v in table.column(header) if v))[:3])
            field, confidence, reason = guess.get(header, (False, 0, "Nothing similar. It won't be moved."))
            row = {"file_id": self.id, "sequence": i, "name": header, "sample": sample[:120], "field": field and f"{self.entity}.{field}", "confidence": round(confidence * 100), "reason": reason}
            if header in before:
                row.update(field=before[header].field, checked=before[header].checked, confidence=before[header].confidence, reason="Same as the last version")
            rows.append(row)
        self.env["handoff.column"].create(rows)

    def _mapping(self):
        return {c.name: c.field.split(".")[1] for c in self.column_ids if c.field}

    def _compare(self, old):
        """Customers keep working while a move is planned. Say what is different in the newer file."""
        def keyed(f):
            header = next((h for h, n in f._mapping().items() if n == "ref"), None)
            return {row[header].upper(): list(row.values()) for _n, row in f._parsed().rows} if header else {}
        a, b = keyed(old), keyed(self)
        return _("%(new)s new, %(changed)s changed, %(gone)s gone", new=len(b.keys() - a.keys()), changed=sum(a[k] != b[k] for k in a.keys() & b.keys()), gone=len(a.keys() - b.keys()))


class HandoffColumn(models.Model):
    _name = "handoff.column"
    _description = "Column Choice"
    _order = "file_id, sequence"

    file_id = fields.Many2one("handoff.file", required=True, index=True, ondelete="cascade")
    entity = fields.Selection(related="file_id.entity")
    sequence = fields.Integer()
    name = fields.Char("Column in the file", required=True, readonly=True)
    sample = fields.Char("For example", readonly=True)
    field = fields.Selection([(f"{e}.{f.name}", f"{engine.ENTITIES[e]}: {f.label}") for e, fs in engine.FIELDS.items() for f in fs], "Goes to")
    confidence = fields.Integer("Sure", readonly=True)
    reason = fields.Char("Why", readonly=True)
    checked = fields.Boolean("Checked by a person")

    @api.constrains("field")
    def _check_field(self):
        for column in self.filtered("field"):
            if column.field.split(".")[0] != column.entity:
                raise UserError(_("\"%s\" is in a different list. Choose a field from the same one.", column.name))
            if column.file_id.column_ids.filtered(lambda c: c != column and c.field == column.field):
                raise UserError(_("Two columns can't go to the same place. Check \"%s\".", column.name))

    def write(self, vals):
        if "field" in vals and "checked" not in vals:
            vals = {**vals, "checked": True}
        return super().write(vals)
