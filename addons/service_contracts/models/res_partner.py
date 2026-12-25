from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    service_contract_ids = fields.One2many("service.contract", "partner_id")
    service_equipment_ids = fields.One2many("maintenance.equipment", "customer_id")
