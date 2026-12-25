import json
import logging
import time
from collections import Counter

from psycopg2 import Error as DatabaseError

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare

from .. import engine
from ..engine import values

_logger = logging.getLogger(__name__)
# Loading hundreds of records shouldn't write hundreds of log messages.
QUIET = {"tracking_disable": True, "mail_create_nolog": True, "mail_notrack": True, "mail_create_nosubscribe": True}
MODELS = {"customer": "res.partner", "contact": "res.partner", "equipment": "maintenance.equipment", "contract": "service.contract"}


# Only Handoff's own code may set these. Read-only on a form doesn't stop someone calling the API.
GUARDED = {"fingerprint", "summary", "approved_by", "approved_on", "approved_fingerprint", "live_run_id", "found", "accepted_by", "accepted_on"}


class _Rewind(Exception):
    """Raised at the end of a rehearsal so the database forgets it happened."""


class HandoffProject(models.Model):
    _name = "handoff.project"
    _description = "Customer Move"
    _inherit = ["portal.mixin", "mail.thread"]
    _order = "go_live_date, id"

    name = fields.Char(required=True, tracking=True)
    partner_id = fields.Many2one("res.partner", "Contact at the customer", help="Gets the link to answer questions and approve the move.")
    user_id = fields.Many2one("res.users", "Consultant", default=lambda self: self.env.user, tracking=True)
    go_live_date = fields.Date("Go-live date", required=True, default=lambda self: fields.Date.add(fields.Date.context_today(self), days=14), tracking=True,
                               help="Contracts are active or ended as of this day.")
    file_ids = fields.One2many("handoff.file", "project_id", "Files")
    question_ids = fields.One2many("handoff.question", "project_id", domain=[("current", "=", True)])
    fix_ids = fields.One2many("handoff.fix", "project_id")
    run_ids = fields.One2many("handoff.run", "project_id")
    link_ids = fields.One2many("handoff.link", "project_id")

    fingerprint = fields.Char(readonly=True, copy=False)
    summary = fields.Json(readonly=True, copy=False)
    summary_html = fields.Html(compute="_compute_summary_html")
    approved_by = fields.Char(readonly=True, copy=False, tracking=True)
    approved_on = fields.Datetime(readonly=True, copy=False)
    approved_fingerprint = fields.Char(readonly=True, copy=False)
    live_run_id = fields.Many2one("handoff.run", readonly=True, copy=False)
    accepted_by = fields.Char(readonly=True, copy=False, tracking=True)
    accepted_on = fields.Datetime(readonly=True, copy=False)

    open_questions = fields.Integer(compute="_compute_progress")
    last_rehearsal_id = fields.Many2one("handoff.run", compute="_compute_progress")
    stage = fields.Selection([("files", "Files"), ("questions", "Questions"), ("rehearse", "Rehearse"), ("approve", "Customer approves"), ("ready", "Ready"), ("live", "Live"), ("accepted", "Accepted")], compute="_compute_progress")
    blocker = fields.Char(compute="_compute_progress", string="What's next")
    estimate = fields.Char(compute="_compute_estimate", string="Rough effort")
    used_customers = fields.Char(compute="_compute_usage", string="Customers someone has worked on")
    used_equipment = fields.Char(compute="_compute_usage", string="Equipment someone has worked on")
    visits_done = fields.Char(compute="_compute_usage", string="Contracts with a visit done")

    def _compute_access_url(self):
        super()._compute_access_url()
        for project in self:
            project.access_url = f"/my/handoff/{project.id}"

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._guard(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._guard(vals)
        return super().write(vals)

    def _guard(self, vals):
        if not self.env.su and (names := GUARDED & vals.keys()):
            raise UserError(_("Handoff sets this itself: %s", ", ".join(sorted(names))))

    def _get_report_base_filename(self):
        return f"Handoff - {self.name}"

    # ---- Where things stand ----

    @api.depends("file_ids", "question_ids.answered", "question_ids.current", "run_ids", "fingerprint", "approved_fingerprint", "live_run_id", "accepted_on")
    def _compute_progress(self):
        for p in self:
            p.open_questions = len(p.question_ids.filtered(lambda q: q.current and not q.answered))
            p.last_rehearsal_id = p.run_ids.filtered(lambda r: r.kind == "rehearsal")[:1]
            rehearsed = p.last_rehearsal_id.passed and p.last_rehearsal_id.fingerprint == p.fingerprint
            if p.accepted_on:
                p.stage, p.blocker = "accepted", _("Done. The customer accepted the move.")
            elif p.live_run_id:
                p.stage, p.blocker = "live", _("Waiting for the customer to accept.")
            elif not p.summary:
                p.stage, p.blocker = "files", _("Add the customer's files, then choose Check Files.")
            elif p.open_questions:
                p.stage, p.blocker = "questions", _("1 question still needs an answer.") if p.open_questions == 1 else _("%s questions still need an answer.", p.open_questions)
            elif not rehearsed:
                stale = p.last_rehearsal_id and p.last_rehearsal_id.fingerprint != p.fingerprint
                p.stage, p.blocker = "rehearse", _("Something changed since the last rehearsal. Run it again.") if stale else _("The last rehearsal didn't pass. Read what failed.") if p.last_rehearsal_id else _("Run a rehearsal.")
            elif p.approved_fingerprint != p.fingerprint:
                p.stage, p.blocker = "approve", _("The customer has to approve the rehearsal.")
            else:
                p.stage, p.blocker = "ready", _("Ready to go live.")

    @api.depends("file_ids.column_ids.field", "file_ids.unsure", "question_ids.answered")
    def _compute_estimate(self):
        """For scoping a move before it is sold. The hours per item are guesses, written down so they can be corrected."""
        for p in self:
            unsure = sum(p.file_ids.mapped("unsure"))
            hours = 2 + 1.5 * len(p.file_ids) + 0.25 * unsure + 0.2 * len(p.question_ids) + sum(p.file_ids.mapped("rows")) / 2000
            p.estimate = _("About %(low)s to %(high)s hours: %(files)s files, %(columns)s unclear columns, %(questions)s questions", low=round(hours * 0.8), high=round(hours * 1.4), files=len(p.file_ids), columns=unsure, questions=len(p.question_ids)) if p.file_ids else False

    @api.depends("summary")
    def _compute_summary_html(self):
        for p in self:
            p.summary_html = self.env["ir.qweb"]._render("handoff.summary_table", {"s": p.summary}) if p.summary else False

    def _not_customer_staff(self):
        """Whoever moved the data, Odoo itself, and visitors to public pages. Their changes don't show that anyone uses the system."""
        return [self.live_run_id.create_uid.id, SUPERUSER_ID, self.env.ref("base.public_user").id]

    def _compute_usage(self):
        """After go-live: is anyone actually using what was moved?"""
        for p in self:
            p.used_customers = p.used_equipment = p.visits_done = False
            if not p.live_run_id:
                continue
            for entity, name in (("customer", "used_customers"), ("equipment", "used_equipment")):
                ids = p.link_ids.filtered(lambda l, e=entity: l.entity == e).mapped("res_id")
                touched = self.env[MODELS[entity]].search_count([("id", "in", ids), ("write_date", ">", p.live_run_id.create_date), ("write_uid", "not in", p._not_customer_staff())])
                p[name] = _("%(n)s of %(all)s", n=touched, all=len(ids))
            contracts = self.env["service.contract"].browse(p.link_ids.filtered(lambda l: l.entity == "contract").mapped("res_id")).exists().filtered(lambda c: c.state == "active")
            p.visits_done = _("%(n)s of %(all)s active", n=len(contracts.filtered(lambda c: "done" in c.visit_ids.mapped("state"))), all=len(contracts))

    # ---- Reading the files ----

    def _is_customer_ref(self, ref):
        f = self.file_ids.filtered(lambda f: f.entity == "customer")
        header = next((h for h, n in f._mapping().items() if n == "ref"), None) if f else None
        return bool(header) and ref.upper() in {v.upper() for v in f._parsed().column(header)}

    def _plan(self):
        self.ensure_one()
        if not self.file_ids:
            raise UserError(_("Add the customer's files first."))
        try:
            return engine.analyse({f.entity: f._parsed() for f in self.file_ids}, {f.entity: f._mapping() for f in self.file_ids},
                                  {q.key: q.answer for q in self.with_context(active_test=False).env["handoff.question"].search([("project_id", "=", self.id), ("answer", "!=", False)])}, self.go_live_date)
        except ValueError as e:
            raise UserError(str(e)) from e

    def action_check(self):
        """Read everything again and update the questions. Safe to run at any time."""
        for project in self:
            plan = project._plan()
            Question = self.env["handoff.question"]
            known = {q.key: q for q in Question.search([("project_id", "=", project.id)])}
            for q in plan.questions:
                vals = {"kind": q.kind, "name": q.text, "options": q.options, "examples": q.examples, "free": q.free, "rows": q.rows, "current": True}
                if q.key in known:
                    known.pop(q.key).write(vals)
                else:
                    Question.create({"project_id": project.id, "key": q.key, **vals})
            for old in known.values():
                old.current = False
            project.fix_ids.unlink()
            self.env["handoff.fix"].create([{"project_id": project.id, "name": k, **v} for k, v in plan.fixes.items()])
            project.sudo().write({"fingerprint": plan.fingerprint(), "summary": project._summarise(plan), "found": engine.findings(plan, project.go_live_date)})
            project.invalidate_recordset(["question_ids"])
        return True

    def _summarise(self, plan):
        table = []
        for entity, fates in plan.fates.items():
            c = Counter(f.split(":")[0] for f in fates.values())
            table.append({"name": engine.ENTITIES[entity], "rows": len(fates), "load": c["load"], "merged": c["merged"], "left_out": c["left out"], "waiting": c["waiting"]})
        reasons = Counter((engine.ENTITIES[e], f) for e, fates in plan.fates.items() for f in fates.values() if f.startswith("left out"))
        return {"table": table, "money": {k.replace(" ", "_"): f"{v:.2f}" for k, v in plan.money.items()}, "reasons": [{"list": e, "why": f.split(": ", 1)[1], "rows": n} for (e, f), n in reasons.most_common()]}

    # ---- Loading ----

    def _values(self, entity, record, ids):
        """Clean data -> Odoo fields."""
        d = record.data
        if entity == "customer":
            country = d["province"] and self.env.ref("base.ca" if d["province"] in values.CANADA else "base.us")
            state = country and self.env["res.country.state"].search([("country_id", "=", country.id), ("code", "=", d["province"])], limit=1)
            return {"name": d["name"], "ref": record.key, "is_company": True, "street": d["street"] or False, "city": d["city"] or False, "zip": d["postal"] or False, "phone": d["phone"] or False,
                    "email": d["email"] or False, "comment": d["notes"] or False, "former_refs": d.get("former") or False, "state_id": state.id if state else False, "country_id": country.id if country else False}
        if entity == "contact":
            return {"name": d["contact"], "type": "contact", "parent_id": ids["customer", record.key]}
        if entity == "equipment":
            category = self._category(d["category"]) if d["category"] else False
            return {"name": d["name"], "serial_no": record.key, "customer_id": ids["customer", d["customer_ref"]], "category_id": category, "model": d["model"] or False, "install_date": d["installed"] or False}
        return {"name": record.key, "plan": d["name"] or False, "partner_id": ids["customer", d["customer_ref"]], "value": float(d["value"]), "date_start": d["start"], "date_end": d["end"] or False,
                "visits_per_year": d["visits"] or 0, "state": d["status"]}

    def _category(self, name):
        cache = self.env.context["handoff_categories"]
        if name.lower() not in cache:
            Category = self.env["maintenance.equipment.category"]
            cache[name.lower()] = (Category.search([("name", "=ilike", name)], limit=1) or Category.create({"name": name})).id
        return cache[name.lower()]

    @staticmethod
    def _plain(vals):
        """Values in a form that survives JSON, so later comparisons are fair."""
        return json.loads(json.dumps(vals, default=str))

    def _current(self, records, names):
        out = {}
        for row in records.read(names, load=False):
            out[row.pop("id")] = {k: str(v) if hasattr(v, "isoformat") else str(v) if v.__class__.__name__ == "Markup" else v for k, v in row.items()}
        return out

    @staticmethod
    def _same(a, b):
        if isinstance(a, float) or isinstance(b, float):
            return float_compare(float(a or 0), float(b or 0), precision_digits=2) == 0
        a, b = a or False, b or False
        if isinstance(a, str) and isinstance(b, str):  # rich text fields come back wrapped in a paragraph
            a, b = (x.removeprefix("<p>").removesuffix("</p>") for x in (a, b))
        return a == b

    def _load(self, plan, strict):
        """Create or update everything in order. Returns what happened."""
        self = self.with_context(**QUIET, handoff_categories={})
        done, lines, ids = Counter(), [], {}
        links = {(l.entity, l.key): l for l in self.link_ids}
        for link in self.link_ids:
            ids[link.entity, link.key] = link.res_id
        for entity in ("customer", "contact", "equipment", "contract"):
            Model = self.env[MODELS[entity]]
            records = [r for r in plan.records.get("customer", []) if r.data["contact"]] if entity == "contact" else plan.records.get(entity, [])
            fresh = [r for r in records if (entity, r.key) not in links]
            existing = [r for r in records if (entity, r.key) in links]
            ready = []
            for r in fresh:
                try:
                    ready.append((r, self._values(entity, r, ids)))
                except KeyError:
                    lines.append({"result": "failed", "name": r.key, "message": _("Its customer didn't load.")})
            for r, new in self._add_record(Model, ready, strict, lines):
                ids[entity, r.key] = new.id
            self.env["handoff.link"].sudo().create([{"project_id": self.id, "entity": entity, "key": r.key, "res_model": Model._name, "res_id": ids[entity, r.key], "loaded": self._plain(v)} for r, v in ready if (entity, r.key) in ids])
            done["created"] += sum((entity, r.key) in ids for r, _v in ready)
            self._change_record(Model, entity, existing, links, ids, done, lines)
            for (e, key) in links.keys() - {(entity, r.key) for r in records}:
                if e == entity:
                    lines.append({"result": "missing", "name": key, "message": _("It was moved before but isn't in the files now. Nothing was deleted.")})
        self.env["service.contract"].browse([i for (e, _k), i in ids.items() if e == "contract"]).exists().plan_next_visit(self.go_live_date)
        self.env.flush_all()
        done["failed"] = sum(l["result"] == "failed" for l in lines)
        return done, lines

    def _add_record(self, Model, ready, strict, lines):
        if not ready:
            return []
        try:
            with self.env.cr.savepoint():
                return list(zip([r for r, _v in ready], Model.create([v for _r, v in ready])))
        except (ValidationError, UserError, DatabaseError) as error:
            if strict:
                raise UserError(_("Nothing was loaded. %s", error)) from error
        # Something in the batch is wrong. Go one at a time so a rehearsal names every bad record, not just the first.
        out = []
        for r, v in ready:
            try:
                with self.env.cr.savepoint():
                    out.append((r, Model.create(v)))
                    self.env.flush_all()
            except (ValidationError, UserError, DatabaseError) as error:
                lines.append({"result": "failed", "name": r.key, "message": str(error).strip().splitlines()[0][:200]})
        return out

    def _change_record(self, Model, entity, records, links, ids, done, lines):
        """A newer file after go-live. Change only what the customer changed, and never undo someone's work in Odoo."""
        alive = Model.browse([links[entity, r.key].res_id for r in records]).exists()
        for r in records:
            link = links[entity, r.key]
            if link.res_id not in alive.ids:
                lines.append({"result": "gone", "name": r.key, "message": _("Someone deleted it in Odoo, so it was not brought back.")})
                continue
            new, base = self._plain(self._values(entity, r, ids)), link.loaded
            changed = [k for k in new if not self._same(new[k], base.get(k))]
            if not changed:
                continue
            now = self._current(Model.browse(link.res_id), changed)[link.res_id]
            write = {k: new[k] for k in changed if self._same(now[k], base.get(k))}
            for k in set(changed) - set(write):
                if not self._same(now[k], new[k]):
                    done["kept"] += 1
                    lines.append({"result": "kept", "name": f"{r.key}, {Model._fields[k].string}", "message": _("The file says %(new)s, but someone set it to %(now)s in Odoo. Kept theirs.", new=new[k], now=now[k])})
            if write:
                Model.browse(link.res_id).write(write)
                link.sudo().loaded = {**base, **write}
                done["updated"] += 1

    # ---- Proving it ----

    def _checks(self, plan, update=False):
        """Compare the raw files with what the database now holds. Reads everything back instead of trusting the load.

        After go-live (update) people have been working in Odoo, so their edits are counted instead of being called errors.
        """
        self.env.flush_all()
        self.env.invalidate_all()
        links = self.env["handoff.link"].search([("project_id", "=", self.id)])
        checks = []
        rows = sum(len(f) for f in plan.fates.values())
        kinds = Counter(f.split(":")[0] for fates in plan.fates.values() for f in fates.values())
        raw = sum(len(f._parsed().rows) for f in self.file_ids)
        checks.append((_("Every row has an ending"), _("%s rows", raw), _("%(a)s loaded, %(b)s merged, %(c)s left out, %(d)s waiting", a=kinds["load"], b=kinds["merged"], c=kinds["left out"], d=kinds["waiting"]), raw == rows and not kinds["waiting"]))
        for entity in plan.records if not update else ():
            found = self.env[MODELS[entity]].search_count([("id", "in", links.filtered(lambda l, e=entity: l.entity == e).mapped("res_id"))])
            checks.append((engine.ENTITIES[entity], str(len(plan.records[entity])), str(found), len(plan.records[entity]) == found))
        if "contract" in plan.records and not update:
            self.env.cr.execute("SELECT coalesce(sum(value), 0) FROM service_contract WHERE id IN (SELECT res_id FROM handoff_link WHERE project_id = %s AND entity = 'contract')", [self.id])
            total, m = self.env.cr.fetchone()[0], plan.money
            typed = sum((r.data["value"] for r in plan.records["contract"]), 0) - m["load"]  # values the customer gave us in an answer
            text = _("%(file)s in the file, less %(out)s left out or merged", file=f"{m['file']:,.2f}", out=f"{m['left out'] + m['merged']:,.2f}") + (_(", less %s waiting", f"{m['waiting']:,.2f}") if m["waiting"] else "") + (_(", plus %s from answers", f"{typed:,.2f}") if typed else "")
            checks.append((_("Yearly contract value"), text, f"{total:,.2f}", float_compare(float(m["file"] - m["left out"] - m["merged"] - m["waiting"] + typed), float(total), precision_digits=2) == 0))
        compared, differ = 0, []
        for entity in ("customer", "contact", "equipment", "contract"):
            group = links.filtered(lambda l, e=entity: l.entity == e)
            if not group:
                continue
            now = self._current(self.env[MODELS[entity]].browse(group.mapped("res_id")).exists(), list(group[0].loaded))
            for link in group:
                for k, v in link.loaded.items():
                    compared += 1
                    if link.res_id not in now or not self._same(now[link.res_id][k], v):
                        differ.append(f"{link.key} {k}")
        checks.append((_("Every value, read back"), _("%s values", f"{compared:,}"), _("all the same") if not differ else _("%(n)s edited in Odoo since", n=len(differ)) if update else _("%(n)s differ, like %(x)s", n=len(differ), x=differ[0]), update or not differ))
        return [{"name": n, "expected": e, "actual": a, "passed": p} for n, e, a, p in checks]

    def action_rehearse(self):
        """Do the whole move for real inside the database, check it, then rewind as if it never happened."""
        self.ensure_one()
        if self.live_run_id:
            raise UserError(_("This customer is already live."))
        self.action_check()
        plan, start, result = self._plan(), time.time(), {}
        try:
            with self.env.cr.savepoint():
                done, lines = self._load(plan, strict=False)
                loaded = time.time() - start
                result.update(done=done, lines=lines, checks=self._checks(plan))
                result["proof"] = self._prove(plan, result["checks"], loaded)
                raise _Rewind
        except _Rewind:
            self.env.invalidate_all()
        for r in self.requirement_ids.filtered(lambda r: r.id in result["proof"]):
            passed, evidence = result["proof"][r.id]
            r.sudo().write({"result": "passed" if passed else "failed", "evidence": evidence})
        return self._record("rehearsal", plan, result, time.time() - start)

    def _record(self, kind, plan, result, seconds):
        done = result["done"]
        run = self.env["handoff.run"].sudo().create({
            "project_id": self.id, "kind": kind, "fingerprint": plan.fingerprint(), "seconds": seconds, "passed": all(c["passed"] for c in result["checks"]) and not done["failed"],
            **{k: done[k] for k in ("created", "updated", "kept", "failed")}, "line_ids": [(0, 0, l) for l in result["lines"][:500]], "check_ids": [(0, 0, c) for c in result["checks"]]})
        run = run.sudo(False)
        self.message_post(body=_("%(kind)s: %(n)s records in %(s)s seconds. %(result)s", kind=dict(run._fields["kind"].selection)[kind], n=done["created"] + done["updated"], s=round(seconds, 1), result=_("Every check passed.") if run.passed else _("Something needs attention.")))
        return run

    def _need_lead(self):
        if not self.env.user.has_group("handoff.group_manager"):
            raise UserError(_("Only a Handoff lead can do this."))

    def action_go_live(self):
        """The same load as the rehearsal, kept this time. One transaction: all of it arrives, or none of it."""
        self.ensure_one()
        self._need_lead()
        self.action_check()
        if self.live_run_id and not self.accepted_on:
            pass  # a newer file after go-live
        elif self.stage != "ready":
            raise UserError(_("Not yet. %s", self.blocker))
        if self.open_questions:
            raise UserError(_("Not yet. Questions from the newer file that still need an answer: %s", self.open_questions))
        plan, start = self._plan(), time.time()
        done, lines = self._load(plan, strict=True)
        checks = self._checks(plan, update=bool(self.live_run_id))
        if not self.live_run_id and not all(c["passed"] for c in checks):
            raise UserError(_("Nothing was loaded, because a check failed: %s", ", ".join(c["name"] for c in checks if not c["passed"])))
        run = self._record("live", plan, {"done": done, "lines": lines, "checks": checks}, time.time() - start)
        self.sudo().live_run_id = self.live_run_id or run
        return run

    def action_undo(self):
        """Take the move back out, unless someone has started working on it."""
        self.ensure_one()
        self._need_lead()
        if not self.live_run_id:
            raise UserError(_("There is nothing to undo."))
        if self.accepted_on:
            raise UserError(_("The customer has accepted this move. Undoing it now would delete their live data."))
        self.env.flush_all()
        touched = []
        for entity in ("contract", "equipment", "contact", "customer"):
            group = self.link_ids.filtered(lambda l, e=entity: l.entity == e)
            records = self.env[MODELS[entity]].browse(group.mapped("res_id")).exists()
            now = self._current(records, list(group[0].loaded)) if group else {}
            touched += [l.key for l in group if l.res_id in now and any(not self._same(now[l.res_id][k], v) for k, v in l.loaded.items())]
            if entity == "contract":
                touched += records.filtered(lambda c: "done" in c.visit_ids.mapped("state")).mapped("name")
        if touched:
            raise UserError(_("Not undone. Someone has already worked on %(n)s of these records: %(names)s", n=len(set(touched)), names=", ".join(sorted(set(touched))[:8])))
        start, removed = time.time(), 0
        try:
            with self.env.cr.savepoint():
                for entity in ("contract", "equipment", "contact", "customer"):
                    records = self.env[MODELS[entity]].browse(self.link_ids.filtered(lambda l, e=entity: l.entity == e).mapped("res_id")).exists()
                    removed += len(records)
                    records.sudo().unlink()
                    self.env.flush_all()
        except (ValidationError, UserError, DatabaseError) as error:
            raise UserError(_("Not undone. Something new in Odoo depends on these records. %s", str(error).splitlines()[0])) from error
        self.link_ids.sudo().unlink()
        self.sudo().write({"live_run_id": False, "approved_by": False, "approved_on": False, "approved_fingerprint": False})
        run = self.env["handoff.run"].sudo().create({"project_id": self.id, "kind": "undo", "passed": True, "seconds": time.time() - start})
        self.message_post(body=_("Undone. %s records were removed.", removed))
        return run

    # ---- What the customer does ----

    def _approve(self, who):
        self.ensure_one()
        if self.stage != "approve":
            raise UserError(_("There's nothing to approve right now."))
        self.sudo().write({"approved_by": who, "approved_on": fields.Datetime.now(), "approved_fingerprint": self.fingerprint})

    def _accept(self, who):
        self.ensure_one()
        if self.stage != "live":
            raise UserError(_("There's nothing to accept right now."))
        self.sudo().write({"accepted_by": who, "accepted_on": fields.Datetime.now()})

    def action_open_portal(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": self.get_portal_url(), "target": "new"}

    # ---- For scripts, through Odoo's API ----

    def add_file(self, name, content):
        """content is the file in base64."""
        self.ensure_one()
        f = self.env["handoff.file"].create({"project_id": self.id, "name": name, "data": content})
        return {"id": f.id, "list": f.entity, "rows": f.rows, "columns_to_check": f.unsure, "changes": f.changes or None}

    def status(self):
        self.ensure_one()
        run = self.last_rehearsal_id
        return {"stage": self.stage, "next": self.blocker, "summary": self.summary, "questions": [{"id": q.id, "text": q.name, "options": q.options, "rows": q.rows} for q in self.question_ids if not q.answered],
                "last_rehearsal": run and {"passed": run.passed, "seconds": run.seconds, "checks": run.check_ids.read(["name", "expected", "actual", "passed"], load=False)} or None}
