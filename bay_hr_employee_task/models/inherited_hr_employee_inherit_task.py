# coding=utf-8

from odoo import models, fields, api


class InheritedHREmployee(models.Model):
    """ Inherited HR Employee to add a flag whether the employee can employee requisition or not """
    _inherit = 'hr.employee'

    #task_line = fields.One2many('hr.employee.task','employee_id', string='Task Line')
    