from odoo import models, fields, api

class EarnedLeaveConfig(models.Model):
    _name = 'earned.leave.config'
    _description = "Earned Leave Configuration"
    _rec_name = 'employee'

    employee = fields.Many2one('hr.employee', string="Name", required=True)
    date_to = fields.Date(string="Date To", required=True)
    company_id = fields.Many2one('res.company', string="Company", required=True)
    set_value = fields.Float(string="Leave Hour", help="Set value for earn leave hour to update", required=True)
