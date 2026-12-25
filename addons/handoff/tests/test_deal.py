from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from .common import MoveCase

CHECKS = ("rows", "money", "time", "visits", "renewals", "website", "old_numbers")
NUMBERS = {"retype_hours": (10, 16), "retype_saved": (40, 70), "hour_cost": (30, 38), "lapsed_value": (80000, 80000), "lapsed_kept": (20, 40), "margin": (25, 40), "setup_price": (4500, 6000), "year_price": (6000, 6000)}


class DealCase(MoveCase):
    def deal(self, files=None):
        project = self.start(files)
        project.write({"requirement_ids": [(0, 0, {"name": c, "check": c, "target": 60}) for c in CHECKS] + [(0, 0, {"name": "Works offline", "fit": "no"})],
                       "input_ids": [(0, 0, {"key": k, "low": a, "high": b, "source": "test"}) for k, (a, b) in NUMBERS.items()]})
        return project


@tagged("post_install", "-at_install")
class TestDeal(DealCase):
    def proof(self, project):
        return {r.check: r.result for r in project.requirement_ids if r.check}

    def test_proof_of_concept_passes_and_leaves_nothing(self):
        project = self.answer_all(self.deal())
        before = {m: self.env[m].search_count([]) for m in ("service.request", "service.connection", "service.visit", "res.partner")}
        project.action_rehearse()
        self.assertEqual(self.proof(project), dict.fromkeys(CHECKS, "passed"), project.requirement_ids.mapped("evidence"))
        self.assertEqual({m: self.env[m].search_count([]) for m in before}, before)
        self.assertEqual(project.proven, "7 of 7 proven with their data")
        self.assertFalse(project.requirement_ids.filtered(lambda r: not r.check).result)

    def test_proof_of_concept_can_fail(self):
        """A score that can't be bad proves nothing."""
        project = self.deal()
        project.requirement_ids.filtered(lambda r: r.check == "time").target = 0
        project.action_rehearse()      # with questions still open
        proof = self.proof(project)
        self.assertEqual((proof["rows"], proof["time"]), ("failed", "failed"))

    def test_results_cannot_be_typed_in(self):
        project = self.deal()
        with self.assertRaisesRegex(UserError, "come from a rehearsal"):
            project.requirement_ids[0].result = "passed"
        self.answer_all(project).action_rehearse()
        r = project.requirement_ids[0]
        r.check = "money"
        self.assertFalse(r.result, "A result for another check must not stay")

    def test_findings_match_the_files(self):
        project = self.answer_all(self.deal())
        found = {f["key"]: f for f in project.found}
        contracts = self.truth["contract"]
        soon = str(project.go_live_date + timedelta(days=90))
        self.assertEqual(found["ending"]["count"], len([k for k in contracts if k["status"] == "active" and k["end"] <= soon]))
        covered = {k["customer_ref"] for k in contracts if k["status"] == "active"}
        self.assertEqual(found["uncovered"]["count"], len({e["customer_ref"] for e in self.truth["equipment"]} - covered))

    def test_business_case_says_what_is_missing(self):
        project = self.deal()
        self.assertGreater(project._case()["high"]["net"], project._case()["low"]["net"])
        project.input_ids.filtered(lambda l: l.key == "margin").unlink()
        self.assertIn("What's left of a renewed contract", project._case()["missing"])

    def test_measures_follow_the_real_data(self):
        project = self.answer_all(self.deal())
        project.write({"measure_ids": [(0, 0, {"name": c, "check": c, "before": "?", "target": t}) for c, t in (("on_time", 90), ("lapsed", 0), ("typed", 50), ("people", 1), ("temporary", 0))]})
        project.action_rehearse()
        project._approve("Dana")
        project.with_user(self.lead).action_go_live()
        now = {m.check: m for m in project.measure_ids}
        self.assertEqual((now["temporary"].value, now["temporary"].met), (3, False))
        self.assertTrue(now["temporary"].advice)
        contract = project._moved("contract").filtered(lambda c: c.state == "active" and c.next_visit)[0]
        contract.visit_ids.date = fields.Date.today()
        project.measure_ids.invalidate_recordset()
        self.assertEqual(now["on_time"].value, 0)
        contract.visit_ids.action_done()
        self.env.flush_all()
        # Everything in a test is saved by one user, so say who did what.
        self.env.cr.execute("UPDATE service_visit SET write_uid = %s", [self.lead.id])
        self.env.cr.execute("UPDATE service_contract SET write_uid = %s WHERE id = %s", [self.user.id, contract.id])
        self.env.invalidate_all()
        project.measure_ids.invalidate_recordset()
        self.assertEqual((now["on_time"].value, now["on_time"].met), (100, True))
        self.assertEqual(now["people"].value, 1)


@tagged("post_install", "-at_install")
class TestDealPages(DealCase, HttpCase):
    def open(self, page):
        self.env.flush_all()
        return self.url_open(f"/my/handoff/{self.project.id}/{page}?access_token={self.project.access_token}")

    def test_pages_are_private_until_shared(self):
        self.project = self.deal()
        self.project._portal_ensure_token()
        self.assertEqual(self.open("proposal").status_code, 404)
        self.assertEqual(self.open("results").status_code, 404)
        self.project.share_proposal = True
        page = self.open("proposal")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Not possible", page.text)
        self.assertIn("the file still says active", page.text)
        self.assertEqual(self.open("proposal.pdf").status_code, 200)
        self.assertEqual(self.url_open(f"/my/handoff/{self.project.id}/proposal?access_token=guess").status_code, 404)
