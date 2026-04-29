from odoo import models, fields, api


class EmployeeRelax(models.Model):
    _inherit = 'hr.employee'

    relax_time = fields.Boolean(string="Relax Time Limit", default=True, help="Enable Relax Time for this Employee")
