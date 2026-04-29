import math
from odoo import api, fields, models, _
from datetime import date, datetime


class LateShow(models.TransientModel):
    _name = 'late.show'
    _description = "late min update"

    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")

    def action_update_late_check_in(self):
        attendances = self.env['hr.attendance'].search([
            ('check_in', '>=', self.date_from),
            ('check_in', '<=', self.date_to)
        ])
        for rec in attendances:
            if rec.check_in and rec.employee_id.contract_id:
                week_day = rec.check_in.strftime('%A').lower()  # Get the full weekday name (e.g., 'friday')
                # Check if the employee's contract marks this day as a weekend
                if getattr(rec.employee_id.contract_id, week_day, False):
                    rec.late_check_in = 0  # Update late_check_in to 0 if it's a weekend



