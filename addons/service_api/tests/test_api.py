import json
import time
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from ..models.connection import sign


@tagged("post_install", "-at_install")
class TestApi(HttpCase):
    def setUp(self):
        super().setUp()
        today = fields.Date.today()
        self.web = self.env["service.connection"].create({"name": "Website", "code": "web", "key": "k1"})
        self.partner = self.env["res.partner"].create({"name": "Maple Foods", "ref": "C-1", "is_company": True, "former_refs": "C-9, C-90"})
        self.lapsed = self.env["res.partner"].create({"name": "Elm Dental", "ref": "C-2", "is_company": True})
        self.contract = self.env["service.contract"].create({"name": "K-1", "partner_id": self.partner.id, "date_start": today - timedelta(days=30), "date_end": today + timedelta(days=300), "visits_per_year": 4})
        self.contract.plan_next_visit()
        self.env["service.contract"].create({"name": "K-2", "partner_id": self.lapsed.id, "date_start": today - timedelta(days=400), "date_end": today - timedelta(days=5)})

    def call(self, data=None, key="k1", off=0, path="", method="POST", raw=None, **headers):
        body = raw if raw is not None else json.dumps(data).encode() if data else b""
        stamp = str(int(time.time()) + off)
        h = {"X-Connection": "web", "X-Timestamp": stamp, "X-Signature": sign(key, stamp, body), "Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
        self.env.flush_all()
        r = self.opener.request(method, self.base_url() + "/service/v1/requests" + path, data=body, headers={k: v for k, v in h.items() if v is not None})
        self.env.invalidate_all()
        return r.status_code, r.json()

    def ask(self, id="a1", customer="C-1", **more):
        return {"id": id, "customer": customer, "summary": "No cooling", **more}

    def refused(self, code, result):
        self.assertEqual(result[1]["error"]["code"], code)
        self.assertTrue(result[1]["error"]["fix"])
        self.assertEqual(self.env["service.call"].browse(result[1]["call"]).code, code)

    def test_a_request_becomes_a_visit(self):
        before = self.contract.next_visit
        status, out = self.call(self.ask(urgency="urgent"))
        self.assertEqual((status, out["covered_by"], out["status"]), (201, "K-1", "booked"))
        self.assertEqual(out["visit_date"], str(fields.Date.today() + timedelta(days=1)))
        self.assertEqual(self.contract.next_visit, before, "A service call must not move the maintenance schedule")
        self.assertEqual(self.call(method="GET", path="/a1")[1]["request"], out["request"])

    def test_sending_it_again_changes_nothing(self):
        first = self.call(self.ask())
        again = self.call(self.ask())
        self.assertEqual((again[0], again[1]["repeat"], again[1]["request"]), (200, True, first[1]["request"]))
        self.assertEqual(self.env["service.request"].search_count([]), 1)
        self.refused("id_reused", self.call(self.ask() | {"summary": "Something else"}))

    def test_no_contract_means_a_quote(self):
        status, out = self.call(self.ask(customer="C-2"))
        self.assertEqual((status, out["status"], out["visit_date"]), (201, "quote", None))
        self.assertIn("K-2 ended", out["note"])

    def test_a_merged_number_still_works(self):
        status, out = self.call(self.ask(customer="c-9"))
        self.assertEqual((status, out["customer"]["number"]), (201, "C-1"))
        self.assertIn("merged into C-1", out["note"])
        self.refused("unknown_customer", self.call(self.ask("a2", "C-900")))
        self.refused("unknown_customer", self.call(self.ask("a3", "%")))

    def test_signature(self):
        self.refused("bad_signature", self.call(self.ask(), key="wrong"))
        self.refused("clock", self.call(self.ask(), off=-540))
        self.refused("bad_timestamp", self.call(self.ask(), X_Timestamp=str(int(time.time() * 1000))))
        self.refused("missing_header", self.call(self.ask(), X_Signature=None))
        self.refused("unknown_connection", self.call(self.ask(), X_Connection="nope"))
        self.refused("bad_signature", self.call(self.ask(), X_Signature="é".encode("latin-1")))
        self.assertFalse(self.env["service.request"].search_count([]))

    def test_replacing_a_key_overlaps_for_a_day(self):
        self.web.action_new_key()
        self.assertEqual(self.call(self.ask())[0], 201)
        self.assertEqual(self.call(self.ask("a2"), key=self.web.key)[0], 201)
        self.web.key_changed -= timedelta(hours=25)
        self.refused("old_key", self.call(self.ask("a3")))

    def test_bad_input(self):
        self.refused("bad_json", self.call(raw=b"{"))
        self.refused("bad_json", self.call(raw=b"[1]"))
        self.refused("missing_field", self.call({"id": "x", "customer": "C-1"}))
        self.refused("bad_urgency", self.call(self.ask(urgency="now")))
        self.refused("too_large", self.call(raw=b"x" * 70_000))
        self.refused("not_found", self.call(method="GET", path="/zzz"))
        self.web.paused = True
        self.refused("paused", self.call(self.ask()))

    def test_diagnosis_names_the_cause_and_goes_away_once_fixed(self):
        for i in range(3):
            self.call(self.ask(f"b{i}"), off=-540)
        found = self.web._diagnose()
        self.assertEqual([f["code"] for f in found], ["clock"])
        self.assertIn("9.0 minutes slow", found[0]["why"])
        self.call(self.ask("b9"))
        self.assertFalse(self.web._diagnose())
        self.assertEqual(self.web.health, "good")

    def test_diagnosis_spots_a_new_id_on_every_retry(self):
        for i in range(3):
            self.call(self.ask(f"retry-{i}"))
        self.assertEqual([f["code"] for f in self.web._diagnose()], ["repeats"])

    def test_diagnosis_spots_accents(self):
        """Works for most requests and fails for the French ones: the body changed after it was signed."""
        for i, text in enumerate(["No heat", "Pas de chaleur \u00e0 l'\u00e9tage", "Loud fan", "Fuite pr\u00e8s du compresseur", "No cooling"]):
            data = self.ask(f"f{i}") | {"summary": text}
            signed, sent = json.dumps(data).encode(), json.dumps(data, ensure_ascii=False).encode()
            stamp = str(int(time.time()))
            self.call(raw=sent, X_Timestamp=stamp, X_Signature=sign("k1", stamp, signed))
        found = self.web._diagnose()
        self.assertEqual([f["code"] for f in found], ["bad_signature"])
        self.assertIn("the key is right. Every refused call has an accented letter", found[0]["why"])

    def test_cancelling_frees_the_visit(self):
        self.call(self.ask())
        r = self.env["service.request"].search([])
        r.action_cancel()
        self.assertFalse(r.visit_id)
        self.assertEqual(r.state, "cancelled")

    def test_keys_are_only_for_admins_and_old_calls_are_deleted(self):
        user = self.env["res.users"].create({"name": "U", "login": "u", "group_ids": [(6, 0, [self.env.ref("base.group_user").id])]})
        self.assertNotIn("key", self.web.with_user(user).fields_get())
        self.call(self.ask())
        self.env["service.call"].search([]).came_at -= timedelta(days=31)
        self.env["service.call"]._gc_calls()
        self.assertFalse(self.env["service.call"].search_count([]))
