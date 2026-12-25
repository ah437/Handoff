from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    service_contract_ids = fields.One2many("service.contract", "partner_id")
    service_equipment_ids = fields.One2many("maintenance.equipment", "customer_id")
    former_refs = fields.Char("Former Numbers", help="Numbers this customer had before duplicates were merged. Other systems may still use them.")
