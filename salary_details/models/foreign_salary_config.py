from odoo import models, fields,api, _
from odoo.exceptions import ValidationError


class ForeignSalaryConfig(models.Model):
    _name = "foreign.salary.config"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee")
    year = fields.Date(string="Year")
    year_display = fields.Char(string="Year Display", compute="_compute_year_display")
    basic = fields.Float(string="Basic")
    house_rent = fields.Float(string="House Rent")
    convence = fields.Float(string="Convence")
    medical = fields.Float(string="Medical")
    entertainment = fields.Float(string="Entertainment")
    gross = fields.Float(string="Gross")
    tds = fields.Float(string="TDS")
    emp_remittance = fields.Boolean(string="Employee Remittance", default=False)

    def _compute_year_display(self):
        for record in self:
            record.year_display = record.year and record.year.strftime('%Y') or ''
