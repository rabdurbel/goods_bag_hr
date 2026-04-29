# coding=utf-8
from odoo import fields, models, api, exceptions, _


class BayHrEmployeePromotionDemotionHistory(models.Model):
    """ Model to keep record of employee Promotion and or demotion history """

    _name = 'bay.hr.employee.promotion.demotion.history'
    _description = 'Employee Promotion/Demotion History'

    employee_id = fields.Many2one('hr.employee', string='Employee Name', required=True)
    to_designation = fields.Many2one('hr.job', string="New Designation", required=True)
    type = fields.Selection([
        ('promotion', 'Promotion'),
        ('demotion', 'Demotion'),
        ('re_designation', 'Re-Designation'),
        ('official_transfer', 'Official Transfer'),
    ], required=True, default='')
    effective_date = fields.Date(string="Effective Date", required=True,
                                 help="From when this promotion or demotion will be active")
