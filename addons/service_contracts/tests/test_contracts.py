import datetime

from psycopg2 import IntegrityError

from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

DAY = datetime.date(2027, 1, 4)


@tagged("post_install", "-at_install")
class TestContracts(TransactionCase):
    def contract(self, **vals):
        partner = self.env["res.partner"].create({"name": "Maple Foods"})
        return self.env["service.contract"].create({"name": "K-1", "partner_id": partner.id, "date_start": "2026-01-01", "visits_per_year": 4, **vals})

    def test_finishing_a_visit_plans_the_next_one(self):
        contract = self.contract()
        contract.plan_next_visit(DAY)
        first = contract.visit_ids
        self.assertEqual(first.date, DAY + datetime.timedelta(days=91))
        first.action_done()
        self.assertEqual(len(contract.visit_ids), 2)
        self.assertGreater(contract.next_visit, first.date)

    def test_no_visit_after_the_contract_ends(self):
        contract = self.contract(date_end="2027-02-01")
        contract.plan_next_visit(DAY)
        self.assertFalse(contract.visit_ids)

    def test_ended_contracts_get_no_visits(self):
        contract = self.contract(state="ended")
        contract.plan_next_visit(DAY)
        self.assertFalse(contract.visit_ids)

    @mute_logger("odoo.sql_db")
    def test_dates_must_be_in_order(self):
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.contract(date_end="2025-01-01")
