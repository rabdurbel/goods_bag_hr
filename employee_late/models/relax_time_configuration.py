from odoo import models, api, fields


class RelaxTimeConfiguration(models.Model):
    _inherit = 'res.company'

    relax_time = fields.Boolean(string="Relax Time", default=False, help="Enable Relax Time for Employees")
    relax_time_duration = fields.Float(string="Relax Time Duration", default=0, help="Duration of Relax Time in minutes")
