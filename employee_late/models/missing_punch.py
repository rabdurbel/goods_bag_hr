from odoo import fields, models, api
from datetime import datetime, timedelta

from odoo.exceptions import ValidationError


class MissingPunch(models.Model):
    _name = 'missing.punch'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Punch Missing Details"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee", required=True)
    company = fields.Many2one('res.company', string="Company", required=True)
    missing_date = fields.Date(string="Missing Date", required=True)
    in_punch = fields.Datetime(string="In Punch", tracking=True)
    out_punch = fields.Datetime(string="Out Punch", tracking=True)
    reason = fields.Text(string="Reason", tracking=True, required=True)
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('department', 'Department'),
                              ('hr', 'HR'), ('unit', 'Unit'), ('validate', 'Validate')], string='State',default='draft', tracking=True)


    def action_confirm(self):
        for rec in self:
            rec.state = "confirm"

    def action_validate(self):
        for rec in self:
            # Search for the corresponding attendance record for the employee on the missing date
            attendance_record = self.env['hr.attendance'].search([
                ('employee_id', '=', rec.employee.id),
                ('check_in', '>=', rec.missing_date),
                ('check_in', '<', rec.missing_date + timedelta(days=1))
            ], limit=1)
            if attendance_record:
                # Update check_in if in_punch is provided and should replace the current check_in
                if rec.in_punch:
                    if not attendance_record.check_in or attendance_record.check_in > rec.in_punch:
                        attendance_record.custom_check_in = rec.in_punch

                # Update check_out if out_punch is provided and should replace the current check_out
                if rec.out_punch:
                    if not attendance_record.check_out or attendance_record.check_out < rec.out_punch:
                        attendance_record.custom_check_out = rec.out_punch
            else:
                # If no attendance record is found, create one
                vals = {
                    'employee_id': rec.employee.id,
                    'check_in': rec.in_punch + timedelta(hours=6) if rec.in_punch else rec.missing_date,
                    'check_out': rec.out_punch + timedelta(hours=6) if rec.out_punch else rec.missing_date + timedelta(hours=8), # default work hours
                }
                self.env['hr.attendance'].create(vals)

            # Change the state to validate only after updating attendance
            rec.state = "validate"