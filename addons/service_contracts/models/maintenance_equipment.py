from odoo import fields, models


class MaintenanceEquipment(models.Model):
    _inherit = "maintenance.equipment"

    # Odoo's own partner field on equipment is the vendor, so the customer needs its own.
    customer_id = fields.Many2one("res.partner", "Customer", index=True, ondelete="restrict")
    install_date = fields.Date()
