import re

from odoo.tests import HttpCase, tagged

from .common import MoveCase


@tagged("post_install", "-at_install")
class TestPortal(MoveCase, HttpCase):
    """The customer's page, used over HTTP with no login."""
    customers = 15 + 25

    def setUp(self):
        super().setUp()
        self.project = self.start()
        self.project._portal_ensure_token()
        self.base = f"/my/handoff/{self.project.id}"
        self.env.flush_all()

    def page(self):
        return self.url_open(f"{self.base}?access_token={self.project.access_token}")

    def send(self, path, page=None, **data):
        token = re.search(r'name="csrf_token" value="([^"]+)"', (page or self.page()).text)[1]
        out = self.url_open(self.base + path, data={"csrf_token": token, "access_token": self.project.access_token, **data})
        self.project.invalidate_recordset()
        self.env["handoff.question"].invalidate_model()
        return out

    def test_link_is_private(self):
        self.assertEqual(self.url_open(self.base).status_code, 404)
        self.assertEqual(self.url_open(self.base + "?access_token=guess").status_code, 404)
        self.assertEqual(self.page().status_code, 200)

    def test_customer_answers_and_approves(self):
        for _ in range(6):
            todo = self.project.question_ids.filtered(lambda q: not q.answered)
            if not todo:
                break
            form = {}
            for q in todo:
                answer = next(a for _k, key, a in self.planted if q.key == key or q.key.startswith(key + ":"))
                form[("q_%s" if answer in [o[0] for o in q.options] else "typed_%s") % q.id] = answer
            self.assertIn("Saved", self.send("/answer", who="Dana Okafor", **form).text)
        self.assertEqual(self.project.stage, "rehearse")
        self.assertEqual(set(self.project.question_ids.mapped("answered_by")), {"Dana Okafor"})
        self.project.action_rehearse()
        self.env.flush_all()
        self.assertIn("Type your full name", self.send("/approve", who="x").text)
        self.send("/approve", who="Dana Okafor")
        self.assertEqual((self.project.stage, self.project.approved_by), ("ready", "Dana Okafor"))

    def test_customer_can_download_the_report(self):
        r = self.url_open(f"{self.base}/report?access_token={self.project.access_token}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.url_open(f"{self.base}/report?access_token=guess").status_code, 404)

    def test_a_bad_answer_saves_nothing(self):
        good = self.project.question_ids.filtered(lambda q: q.options and not q.free)[0]
        owner = self.project.question_ids.filtered(lambda q: q.free == "customer")[0]
        r = self.send("/answer", **{f"q_{good.id}": good.options[0][0], f"typed_{owner.id}": "nobody"})
        self.assertIn("Type a customer number from your list", r.text)
        self.assertFalse(good.answered)

    def test_cannot_approve_before_a_rehearsal(self):
        self.assertIn("nothing to approve", self.send("/approve", who="Dana Okafor").text)

    def test_customer_can_send_a_newer_file(self):
        name = next(n for n in self.files if "contracts" in n)
        token = re.search(r'name="csrf_token" value="([^"]+)"', self.page().text)[1]
        url = self.base_url() + self.base + "/file"
        data = {"csrf_token": token, "access_token": self.project.access_token, "entity": "contract"}
        r = self.opener.post(url, data=data, files={"upload": (name, self.files[name])})
        self.assertIn("read the new file", r.text)
        r = self.opener.post(url, data=data, files={"upload": ("virus.exe", b"MZ")})
        self.assertIn("Use a .csv or .xlsx file", r.text)

    def test_names_from_files_are_escaped(self):
        q = self.project.question_ids[0]
        q.sudo().write({"name": "<script>alert(1)</script>"})
        self.env.flush_all()
        self.assertNotIn("<script>alert(1)", self.page().text)
