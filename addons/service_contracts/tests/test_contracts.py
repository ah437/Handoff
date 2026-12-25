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

    def test_office_staff_can_see_customer_equipment(self):
        staff = self.env["res.users"].create({"name": "Marcus", "login": "marcus", "group_ids": [(6, 0, [self.env.ref("base.group_user").id])]})
        partner = self.env["res.partner"].create({"name": "Maple Foods", "is_company": True})
        mine, internal = self.env["maintenance.equipment"].create([{"name": "Chiller", "serial_no": "1", "customer_id": partner.id}, {"name": "Office printer", "serial_no": "2"}])
        self.assertEqual(partner.with_user(staff).service_equipment_ids.mapped("name"), ["Chiller"])
        mine.with_user(staff).serial_no = "3"
        self.assertNotIn(internal, self.env["maintenance.equipment"].with_user(staff).search([]))

    def test_renewing_and_ending(self):
        today = datetime.date.today()
        contract = self.contract(date_end=today - datetime.timedelta(days=3))
        contract.action_renew()
        self.assertIn((contract.date_end - today).days, (362, 363))      # 363 across a leap day
        self.assertTrue(contract.next_visit)
        contract.action_end()
        self.assertEqual((contract.state, contract.next_visit), ("ended", False))
        old = self.contract(name="K-2", date_end="2026-01-02")
        old.action_renew()
        self.assertGreater(old.date_end, today)
