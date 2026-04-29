from odoo import models, fields

class HrLine(models.Model):
    _name = 'hr.line'
    _description = 'HR Line'

    name = fields.Char(string="Line Name", required=True)



