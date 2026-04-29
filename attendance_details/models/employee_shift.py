from odoo import models, fields, api
from datetime import datetime, timedelta


class EmployeeShift(models.Model):
    _name = 'employee.work.shift'
    _description = "Employee Work shifting"

    name = fields.Char(string="Shift Name")
    shift_start_time = fields.Float(string="Start Time")
    shift_end_time = fields.Float(string="End Time")
    shift_type = fields.Char(string="Shift Type")
    company = fields.Many2one('res.company', string="Company")
    cross_day = fields.Boolean(
        string="Cross Day Shift",
        compute="_compute_cross_day",
        store=True
    )

    @api.depends('shift_start_time', 'shift_end_time')
    def _compute_cross_day(self):
        for rec in self:
            rec.cross_day = rec.shift_end_time < rec.shift_start_time