from odoo import models, fields

class HrProcessName(models.Model):
    _name = 'hr.process.name'
    _description = 'HR Process Name'

    name = fields.Char(string="Process Name", required=True)
