from odoo import models, fields, api


class AttendanceDetails(models.Model):
    _name = 'attendance.details'
    _description = "Final Attendance"

    employee_id = fields.Char(string="ID")
    name = fields.Many2one('hr.employee', string="Employee")
    department = fields.Char(string="Department")
    designation = fields.Char(string="Designation")
    late_days = fields.Integer(string="Late Days")
    weekend = fields.Integer(string="Week-End")
    festival_days = fields.Integer(string="Festival")
    casual_leave_hour = fields.Float(string="Casual Leave")
    medical_leave_hour = fields.Float(string="Medical Leave")
    leave_without_hour = fields.Float(string="LWP")
    lieu_leave_hour = fields.Float(string="Lieu Leave")
    spl_leave_hour = fields.Float(string="Special Leave")
    total_leave_days = fields.Float(string="Total Leave(days)")
    absent_days = fields.Integer(string="Absent")
    total_working_day = fields.Char(string="Total Working Days")
    payable_days = fields.Integer(string="Payable Days")
    company = fields.Many2one('res.company', string="Company")
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    state = fields.Selection([('draft', 'Draft'), ('confirmed', 'Confirmed')], default='draft', string="Status")

    def action_confirm_attendance(self):
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            record.write({'state': 'confirmed'})


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    employee_serial = fields.Char(
        string='Employee Serial',
        related='employee_id.employee_id_serial',
        store=True,
        readonly=True
    )