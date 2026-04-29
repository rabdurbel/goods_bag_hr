from odoo import fields, models, api
from datetime import timedelta


class AttendanceGenerate(models.TransientModel):
    _name = 'attendance.generate'
    _description = "attendance generate a lot wise"

    company = fields.Many2one('res.company', string="Company", required=True)
    employee = fields.Many2one('hr.employee', string="Employee", domain="[('company_id', '=', company)]", required=True)
    attendance_date_from = fields.Date(string="Date From", required=True)
    attendance_date_to = fields.Date(string="Date To", required=True)
    check_in_time = fields.Float(string="Check-In Time", default=8.0)  # Default time as 08:00:00
    check_out_time = fields.Float(string="Check-Out Time", default=17.0)  # Default time as 17:00:00

    @api.onchange('company')
    def _onchange_company(self):
        # Update the domain for the employee field when the company is changed
        if self.company:
            return {'domain': {'employee': [('company_id', '=', self.company.id)]}}

    def attendance_generate_employee(self):
        if not (self.company and self.employee and self.attendance_date_from and self.attendance_date_to):
            return
        # Calculate the number of days between the date range
        date_from = fields.Date.from_string(self.attendance_date_from)
        date_to = fields.Date.from_string(self.attendance_date_to)
        date_range = [date_from + timedelta(days=x) for x in range((date_to - date_from).days + 1)]

        # Convert check_in_time and check_out_time to HH:MM:SS format
        check_in_time_str = "{:02d}:{:02d}:00".format(int(self.check_in_time), int((self.check_in_time % 1) * 60))
        check_out_time_str = "{:02d}:{:02d}:00".format(int(self.check_out_time), int((self.check_out_time % 1) * 60))

        # Create attendance records for each date
        for attendance_date in date_range:
            # Check if attendance record already exists for the date
            existing_record = self.env['hr.attendance'].search([
                ('employee_id', '=', self.employee.id),
                ('check_in', '>=', str(attendance_date) + ' 00:00:00'),
                ('check_in', '<=', str(attendance_date) + ' 23:59:59'),
            ])

            if not existing_record:
                # Create a new attendance record
                self.env['hr.attendance'].create({
                    'employee_id': self.employee.id,
                    'check_in': str(attendance_date) + ' ' + check_in_time_str,
                    'check_out': str(attendance_date) + ' ' + check_out_time_str,
                    # Add other relevant fields as needed
                })


