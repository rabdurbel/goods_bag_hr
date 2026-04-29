from odoo import fields, models

class HrSection(models.Model):
    _name = 'hr.section'
    _description = 'HR Section'


    name = fields.Char(required=True, translate=True, help='Section Name', string='Section Name')
