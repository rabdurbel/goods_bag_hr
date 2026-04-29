from odoo import models, fields, api


class EmployeeShift(models.Model):
    _name = 'employee.work.shift'
    _description = "Employee Work shifting"

    name = fields.Char(string="Shift Name")
    shift_start_time = fields.Float(string="Start Time")
    shift_end_time = fields.Float(string="End Time")
    shift_type = fields.Char(string="Shift Type")
    company = fields.Many2one('res.company', string="Company")
