# coding=utf-8

from odoo import fields, models, api


class HRFacilities(models.Model):
    """ HR Facilities model """

    _name = 'bay.hr.facilities'

    particular_id = fields.Many2one('bay.hr.particulars', string="Particular", required=True)
    value = fields.Char(string="Value", help="Put any type of value here")
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)

