# coding=utf-8
from odoo import fields, models, api


class BayHREmployeeJobSeparationRecord(models.Model):
    """ Bay HR Employee Job Separation model """
    _name = 'bay.hr.employee.job.separation'
    _description = "Employee Job Separation"

    employee_id = fields.Many2one('hr.employee', string='Employee Name', required=True)
    separation_type_id = fields.Many2one('bay.hr.employee.job.separation.type', required=True, string='Type')
    effective_date = fields.Date(string="Date", required=True)
    reason = fields.Text(string="Reason")

