from odoo import api, fields, models


class HrContractInherit(models.Model):
    _inherit = 'hr.contract'
    _description = 'Employee Contract inherit'

    tds_amount = fields.Integer(string="TDS")
    meal_amount = fields.Float(string="Meal Cost")
    friday = fields.Boolean( string="Friday")
    saturday = fields.Boolean(string="Saturday")
    sunday = fields.Boolean(string="Sunday")
    monday = fields.Boolean(string="Monday")
    tuesday = fields.Boolean(string="Tuesday")
    wednesday = fields.Boolean(string="Wednesday")
    thursday = fields.Boolean(string="Thursday")
    arrear = fields.Float(string="Inc. Arrear")
    arrear_ot = fields.Float(string="Arrear/OT", store=True, readonly=False)
    allowance = fields.Float(string="Allowance")
    advance = fields.Float(string="Advance Due")
    cost_center = fields.Many2one('res.company', string="Cost Center")
    wage = fields.Monetary('Gross', required=True, tracking=True, help="Employee's monthly gross wage.")
    salary_option = fields.Selection([('bank', 'Bank'), ('cash', 'Cash')], string="Payroll Option", default='bank')



