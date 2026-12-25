import base64
import datetime

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import MoveCase


def everything(env):
    return {m: env[m].search_count([]) for m in ("res.partner", "maintenance.equipment", "service.contract", "service.visit", "handoff.link", "maintenance.equipment.category")}


@tagged("post_install", "-at_install")
class TestMove(MoveCase):

    # ---- Files and questions ----

    def test_files_are_recognised(self):
        project = self.start()
        self.assertEqual(sorted(project.file_ids.mapped("entity")), ["contract", "customer", "equipment"])
        notes = " ".join(project.file_ids.mapped("notes"))
        self.assertIn("older Windows format", notes)
        self.assertIn("total row", notes)

    def test_every_planted_problem_becomes_a_question(self):
        project = self.start()
        self.assertEqual(project.stage, "questions")
        self.answer_all(project)
        asked = self.env["handoff.question"].search([("project_id", "=", project.id)]).mapped("key")
        for kind, key, _answer in self.planted:
            self.assertTrue(any(a == key or a.startswith(key + ":") for a in asked), kind)
        self.assertEqual(project.stage, "rehearse")

    def test_bad_answers_are_refused(self):
        project = self.start()
        q = project.question_ids.filtered(lambda q: q.kind == "owner")[:1]
        with self.assertRaisesRegex(UserError, "customer number from your list"):
            q._answer("C-0000", "Dana")
        q = self.until(project, "money")
        with self.assertRaisesRegex(UserError, "Type an amount"):
            q._answer("lots", "Dana")
        q._answer("$1,200", "Dana")
        self.assertTrue(q.answered)

    def test_two_columns_cannot_share_a_field(self):
        f = self.start().file_ids.filtered(lambda f: f.entity == "customer")
        with self.assertRaisesRegex(UserError, "same place"):
            f.column_ids.filtered(lambda c: c.name == "Town").field = "customer.name"

    # ---- Rehearsal ----

    def test_rehearsal_leaves_nothing_behind(self):
        project = self.answer_all(self.start())
        before = everything(self.env)
        run = project.action_rehearse()
        self.assertEqual(everything(self.env), before)
        self.assertTrue(run.passed)
        self.assertGreater(run.created, 100)
        self.assertEqual(project.stage, "approve")

    def test_rehearsal_names_every_bad_record_at_once(self):
        """Two serials that already exist in Odoo. Both must be reported, not just the first."""
        project = self.answer_all(self.start())
        taken = [e["ref"] for e in self.truth["equipment"][10:12]]
        self.env["maintenance.equipment"].create([{"name": "Already here", "serial_no": s} for s in taken])
        run = project.action_rehearse()
        self.assertFalse(run.passed)
        self.assertEqual(sorted(run.line_ids.filtered(lambda l: l.result == "failed").mapped("name")), sorted(taken))
        self.assertEqual(project.stage, "rehearse")

    # ---- Gates before go-live ----

    def test_cannot_go_live_early(self):
        project = self.start().with_user(self.lead)
        with self.assertRaisesRegex(UserError, "still need an answer"):
            project.action_go_live()
        self.answer_all(project)
        with self.assertRaisesRegex(UserError, "Run a rehearsal"):
            project.action_go_live()
        project.action_rehearse()
        with self.assertRaisesRegex(UserError, "has to approve"):
            project.action_go_live()

    def test_consultant_cannot_go_live(self):
        project = self.ready()
        with self.assertRaisesRegex(UserError, "Only a Handoff lead"):
            project.with_user(self.user).action_go_live()

    def test_consultant_cannot_forge_an_approval(self):
        """The form hides these fields, but the API would still accept them."""
        project = self.answer_all(self.start())
        project.action_rehearse()
        for vals in ({"approved_fingerprint": project.fingerprint, "approved_by": "Dana"}, {"live_run_id": project.last_rehearsal_id.id}):
            with self.assertRaisesRegex(UserError, "sets this itself"):
                project.write(vals)
            with self.assertRaisesRegex(UserError, "sets this itself"):
                project.create({"name": "New", **vals})
        with self.assertRaises(AccessError):
            self.env["handoff.run"].with_user(self.user).create({"project_id": project.id, "kind": "rehearsal", "passed": True, "fingerprint": project.fingerprint})

    def test_changing_anything_cancels_the_approval(self):
        project = self.ready()
        self.assertEqual(project.stage, "ready")
        value = f"{self.truth['contract'][0]['value']:,.2f}".replace(",", "\u00a0").replace(".", ",")
        project.add_file(*self.rewrite("contracts", value, "1,00"))
        with self.assertRaisesRegex(UserError, "Something changed"):
            project.with_user(self.lead).action_go_live()

    # ---- Go-live ----

    def test_result_matches_the_truth(self):
        """Compare Odoo with the known answers, field by field."""
        project = self.live()
        self.assertEqual(project.stage, "live")
        for c in self.truth["customer"]:
            p = self.moved(project, "customer", c["ref"])
            self.assertEqual((p.name, p.city, p.state_id.code, p.zip, p.phone, p.email), (c["name"], c["city"], c["province"], c["postal"], c["phone"], c["email"]))
            self.assertEqual(p.child_ids.name, c["contact"])
        for k in self.truth["contract"]:
            r = self.moved(project, "contract", k["ref"])
            self.assertEqual((r.partner_id.ref, r.value, str(r.date_start), str(r.date_end), r.state, r.visits_per_year), (k["customer_ref"], k["value"], k["start"], k["end"], k["status"], k["visits"]))
        for e in self.truth["equipment"]:
            r = self.moved(project, "equipment", e["ref"])
            if r:
                self.assertEqual((r.customer_id.ref, r.name, str(r.install_date)), (e["customer_ref"], e["name"], e["installed"]))
        temporary = project.link_ids.filtered(lambda l: l.key.startswith("TEMP-"))
        self.assertEqual(len(temporary), 3)
        self.assertEqual(len(project.link_ids.filtered(lambda l: l.entity == "equipment")), len(self.truth["equipment"]))

    def test_active_contracts_get_a_first_visit(self):
        project = self.live()
        contracts = self.env["service.contract"].browse(project.link_ids.filtered(lambda l: l.entity == "contract").mapped("res_id"))
        self.assertTrue(contracts.filtered("next_visit"))
        self.assertFalse(contracts.filtered(lambda c: c.next_visit and (c.state != "active" or c.next_visit > c.date_end)))

    def test_go_live_is_all_or_nothing(self):
        project = self.ready()
        self.env["maintenance.equipment"].create({"name": "Added after the rehearsal", "serial_no": self.truth["equipment"][20]["ref"]})
        before = everything(self.env)
        with self.assertRaisesRegex(UserError, "Nothing was loaded"), self.env.cr.savepoint():
            project.with_user(self.lead).action_go_live()
        self.assertEqual(everything(self.env), before)

    def test_checks_catch_a_changed_value(self):
        """If something alters a value on its way in, the read-back must notice."""
        project = self.live()
        self.moved(project, "contract", self.truth["contract"][0]["ref"]).value += 10
        failed = {c["name"] for c in project._checks(project._plan()) if not c["passed"]}
        self.assertEqual(failed, {"Yearly contract value", "Every value, read back"})

    # ---- Newer files after go-live ----

    def test_newer_file_updates_but_keeps_edits(self):
        project = self.live()
        a, b = self.truth["customer"][20], self.truth["customer"][21]
        mine = self.moved(project, "customer", a["ref"])
        mine.city = "Kingston"  # someone fixed this in Odoo
        name, _data = self.rewrite("Customer", a["street"], a["street"], "cp1252")
        lines = self.files[name].decode("cp1252").splitlines()
        for i, line in enumerate(lines):
            if line.startswith(a["ref"] + ";"):
                lines[i] = line.replace(a["city"], "Windsor")
            if line.startswith(b["ref"] + ";"):
                lines[i] = line.replace(b["city"], "Barrie")
        f = project.add_file(name, base64.b64encode("\n".join(lines).encode("cp1252")).decode())
        self.assertEqual(f["changes"], "0 new, 2 changed, 0 gone")
        run = project.with_user(self.lead).action_go_live()
        self.assertEqual(mine.city, "Kingston")
        self.assertEqual(self.moved(project, "customer", b["ref"]).city, "Barrie")
        self.assertEqual((run.created, run.updated, run.kept), (0, 1, 1))
        self.assertTrue(run.passed)
        self.assertIn("1 edited in Odoo", run.check_ids[-1].actual)
        self.assertIn("Kept theirs", run.line_ids.filtered(lambda l: l.result == "kept").message)

    def test_newer_file_can_raise_a_new_question(self):
        project = self.live()
        k = self.truth["contract"][20]
        name = next(n for n in self.files if "contracts" in n)
        lines = self.files[name].decode().splitlines()
        copy = next(x for x in lines if x.startswith(k["ref"] + ","))
        lines.insert(5, copy.replace(k["ref"], "K-9999").replace(k["customer_ref"], "C-7777"))
        text = "\n".join(lines)
        project.add_file(name, base64.b64encode(text.encode()).decode())
        project.action_check()
        self.assertEqual(project.question_ids.filtered(lambda q: not q.answered).mapped("key"), ["owner:C-7777"])
        with self.assertRaisesRegex(UserError, "still need an answer: 1"):
            project.with_user(self.lead).action_go_live()
        project.action_check()
        q = project.question_ids.filtered(lambda q: not q.answered)
        q._answer(k["customer_ref"], "Dana")
        run = project.with_user(self.lead).action_go_live()
        self.assertEqual((run.created, run.passed), (1, True))
        old = project.question_ids.filtered(lambda q: q.kind == "scope")
        with self.assertRaisesRegex(UserError, "already live"):
            old._answer("skip", "Dana")

    def test_loading_the_same_files_twice_changes_nothing(self):
        project = self.live()
        before = everything(self.env)
        run = project.with_user(self.lead).action_go_live()
        self.assertEqual((run.created, run.updated, run.kept, run.failed), (0, 0, 0, 0))
        self.assertEqual(everything(self.env), before)

    def test_deleted_records_are_not_brought_back(self):
        project = self.live()
        key = self.truth["contract"][0]["ref"]
        self.moved(project, "contract", key).unlink()
        run = project.with_user(self.lead).action_go_live()
        self.assertEqual(run.line_ids.filtered(lambda l: l.result == "gone").name, key)

    # ---- Undo ----

    def test_undo_removes_exactly_what_was_moved(self):
        project = self.ready()
        before = everything(self.env)
        project.with_user(self.lead).action_go_live()
        project.with_user(self.lead).action_undo()
        after = everything(self.env)
        after["maintenance.equipment.category"] = before["maintenance.equipment.category"]  # categories may be shared, so they stay
        self.assertEqual(after, before)
        self.assertEqual(project.stage, "approve")

    def test_undo_refuses_once_people_have_started(self):
        project = self.live()
        visit = self.env["service.visit"].search([], limit=1)
        visit.action_done()
        with self.assertRaisesRegex(UserError, "already worked on 1 of these records"):
            project.with_user(self.lead).action_undo()

    def test_undo_refuses_after_acceptance(self):
        project = self.live()
        project._accept("Dana Okafor")
        with self.assertRaisesRegex(UserError, "accepted this move"):
            project.with_user(self.lead).action_undo()

    # ---- Around the edges ----

    def test_usage_counts_only_other_peoples_work(self):
        project = self.live()
        self.assertTrue(project.used_customers.startswith("0 of"))
        self.env.cr.execute("UPDATE res_partner SET write_date = %s, write_uid = %s WHERE id = %s", [datetime.datetime.now() + datetime.timedelta(minutes=1), self.user.id, self.moved(project, "customer", self.truth["customer"][20]["ref"]).id])
        project.invalidate_recordset()
        self.assertTrue(project.used_customers.startswith("1 of"))

    def test_people_without_the_role_see_nothing(self):
        other = self.env["res.users"].create({"name": "Other", "login": "other", "group_ids": [(6, 0, [self.env.ref("base.group_user").id])]})
        with self.assertRaises(AccessError):
            self.start().with_user(other).read(["name"])

    def test_report_renders(self):
        html, _type = self.env["ir.actions.report"]._render_qweb_html("handoff.action_report", self.ready().ids)
        self.assertIn(b"Every row has an ending", html)
        self.assertIn(b"Dana Okafor", html)
