# coding=utf-8
from odoo import fields, models, api


class BayHrEmployeeTransferHistory(models.Model):
    """ Employee Transfer history model """
    _name = 'bay.hr.employee.transfer.history'
    _description = 'Employee Transfer History'

    # ondelete = 'set null'
    employee_id = fields.Many2one('hr.employee', string='Employee Name', required=True, ondelete='cascade')
    from_location = fields.Char(string="From", required=True)
    to_location = fields.Char(string="To", required=True)
    effective_date = fields.Date(string="Effective Date", required=True)

