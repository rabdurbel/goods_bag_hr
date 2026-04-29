from odoo import models, fields, api, tools, _
from datetime import datetime, timedelta
from odoo.exceptions import Warning


class LieuAttendanceRequest(models.Model):
    _name = 'lieu.attendance'
    _description = "lieu attendance request"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee")
    lieu_datetime_from = fields.Datetime(string="From")
    lieu_datetime_to = fields.Datetime(string="To")
    reason = fields.Text(string="Reason")
    company = fields.Many2one('res.company', compute='_compute_company', store=True,  string="Company")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'),
                              ('validate1', 'Department'),
                              ('hr', 'HR'),
                              ('unit', 'Unit'),
                              ('management', 'Management'),
                              ('done', 'Done'),
                              ], default="draft",
                             string="State")

    @api.depends('employee')
    def _compute_company(self):
        for record in self:
            record.company = record.employee.company_id.id if record.employee else False

    def confirm_employee(self):
        for rec in self:
            rec.state = 'validate1'

    def confirm_department(self):
        for rec in self:
            rec.state = 'hr'

    def confirm_hr(self):
        for rec in self:
            rec.state = 'unit'

    def confirm_unit(self):
        for rec in self:
            rec.state = 'management'

    # def confirm_management(self):
    #     for rec in self:
    #         rec.state = 'done'

    @api.model
    def create_attendance_record(self, check_in, check_out, reason):
        # Create attendance record
        return self.env['hr.attendance'].create({
            'employee_id': self.employee.id,
            'custom_check_in': check_in,
            'custom_check_out': check_out,
            'emp_status': 'lieu',
            'comment': reason,
        })

    def lieu_attendance_generate(self):
        lieu_date_from = fields.Datetime.to_datetime(self.lieu_datetime_from).date()
        lieu_date_to = fields.Datetime.to_datetime(self.lieu_datetime_to).date()
        time_difference = self.lieu_datetime_to - self.lieu_datetime_from
        if time_difference < timedelta(hours=6):
            raise Warning(_("The time difference should be greater than 6 hours."))

        # Search for attendance record for the given employee and date
        attendance_record = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', lieu_date_from),
            ('check_out', '<=', lieu_date_to),
        ], limit=1)
        print("attendance_record :", attendance_record)
        if attendance_record:
            # Update the emp_status field in the lieu.attendance record
            attendance_record.write({'emp_status': 'lieu', 'comment': self.reason})
            message = _('Attendance record updated.')
        else:
            # Create attendance record if not found
            self.create_attendance_record(self.lieu_datetime_from, self.lieu_datetime_to, self.reason)
            message = _('New attendance record created.')
        # Update the state of lieu.attendance record
        self.write({'state': 'done'})
        current_user = self.env.user
        if message:
            # Show a web notification with the message if it's not empty
            self.env['bus.bus'].sendone(
                (self._cr.dbname, 'res.partner', current_user.partner_id.id),
                {'type': 'simple_notification', 'title': _('Success'), 'message': message}
            )
        return True

    def lieu_attendance_cancel(self):
        attendance_record = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', self.lieu_datetime_from),
            ('check_out', '<=', self.lieu_datetime_to),
        ], limit=1)
        print("attendance_record ", attendance_record)
        print("attendance_record :", attendance_record)
        if attendance_record and attendance_record.check_in:
            # Update the emp_status field in the lieu.attendance record
            attendance_record.write({'emp_status': False, 'comment': ''})
            self.write({'state': 'draft'})
            return True
        else:
            return False
