from odoo import fields, models, api
from datetime import datetime, timedelta


class LateDetails(models.Model):
    _name = 'late.details'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Late Details"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee", tracking=True)
    company = fields.Many2one('res.company', string="Company", tracking=True)
    late_dates = fields.Text(string="Dates", tracking=True)
    late_time = fields.Text(string="Late Times", tracking=True)
    late_reason = fields.Text(string="Reason", tracking=True)
    date_from = fields.Date(string="Date From", tracking=True)
    date_to = fields.Date(string="Date To", tracking=True)
    late_approve = fields.Boolean(string="Approve", default=False, tracking=True)
    adjust_lieu_date = fields.Text(string="Adjust Lieu Dates", tracking=True)
    approve_mode = fields.Selection([('approval', 'General Approval'), ('casual', 'Adjust CL'), ('lieu', 'Adjust Lieu'),
                                     ('relax', 'Relax Approval')], required=True, string="Approval Mode", tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('department', 'Department'),
                              ('hr', 'HR'), ('unit', 'Unit'), ('validate', 'Validate'), ('cancel', 'Cancel')], string='State',
                             default='draft', tracking=True)

    def action_confirm(self):
        for rec in self:
            rec.state = "department"

    def confirm_department(self):
        for rec in self:
            rec.state = "hr"

    def confirm_hr(self):
        for rec in self:
            rec.state = "unit"

    def cancel_late(self):
        for rec in self:
            rec.state = "cancel"

    def confirm_unit(self):
        for rec in self:
            if (rec.approve_mode == 'approval' or rec.approve_mode == 'relax') and rec.late_dates:
                late_dates_list = rec.late_dates.split(", ")
                print("late_dates_list", late_dates_list)
                # late_dates_set = set(late_dates_list)
                late_dates_set = {datetime.strptime(date_str.strip(), "%d-%m-%Y").strftime("%Y-%m-%d") for date_str in late_dates_list}
                print("late_dates_set ", late_dates_set)
                # Search hr.attendance for the employee and dates in one go
                attendances = self.env['hr.attendance'].search([
                    ('employee_id', '=', rec.employee.id),
                    ('check_in', '>=', min(late_dates_set) + ' 00:00:00'),
                    ('check_in', '<=', max(late_dates_set) + ' 23:59:59')
                ])
                print("attendances ", attendances)
                for attn in attendances:
                    if not attn.late_approve:
                        attn.late_approve = True
                        rec.late_approve = True
                        rec.state = 'validate'
            elif rec.approve_mode == 'lieu':
                rec.late_adjust_by_lieu()
                rec.late_approve = True
                rec.state = 'validate'
            elif rec.approve_mode == 'casual':
                rec.create_casual_leave(rec)

    def late_adjust_by_lieu(self):
        # Step 1: Parse the values of adjust_late_date and adjust_lieu_date
        if isinstance(self.late_dates, str):
            adjust_late_dates = [date.strip() for date in self.late_dates.split(',') if date.strip()]
        else:
            adjust_late_dates = []

        if isinstance(self.adjust_lieu_date, str):
            adjust_lieu_dates = [date.strip() for date in self.adjust_lieu_date.split(',') if date.strip()]
        else:
            adjust_lieu_dates = []
        # Step 2: Search for corresponding hr.attendance records based on the parsed dates and employee ID
        late_attendance_records = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', min([datetime.strptime(date, '%d-%m-%Y') for date in adjust_late_dates])),
            ('check_in', '<=',
             max([datetime.strptime(date, '%d-%m-%Y') + timedelta(days=1) for date in adjust_late_dates])),
        ])
        lieu_attendance_records = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', min([datetime.strptime(date, '%d-%m-%Y') for date in adjust_lieu_dates])),
            ('check_in', '<=',
             max([datetime.strptime(date, '%d-%m-%Y') + timedelta(days=1) for date in adjust_lieu_dates])),
        ])
        # Step 3: Update the late_adjust and lieu_adjust fields for the found records
        if len(late_attendance_records) >= 3 and len(lieu_attendance_records) >= 1 or (
                len(late_attendance_records) >= 6 and len(lieu_attendance_records) >= 2) or (
                len(late_attendance_records) >= 9 and len(lieu_attendance_records) >= 3):
            for record in late_attendance_records:
                cleaned_dates = [date.strip("[]'") for date in adjust_lieu_dates]
                new_comment = f'Late adjusted by {", ".join(cleaned_dates)}'
                existing_comment = record.comment or ''
                comment = f"{existing_comment}\n{new_comment}"
                record.write({'late_adjusted': True, 'comment': comment})
            for record in lieu_attendance_records:
                new_comment = f'Lieu adjusted by {", ".join(adjust_late_dates)}'
                existing_comment = record.comment or ''
                comment = f"{existing_comment}\n{new_comment}"
                record.write({'lieu_adjusted': True, 'comment': comment})
            message = 'Late and Lieu updated successfully!'
        else:
            message = 'Invalid counts. Please check the number of late and lieu records.'
        # Show a popup message
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': message,
                'sticky': False,
            },
        }

    def create_casual_leave(self, rec):
        if rec.late_dates:
            late_dates_list = rec.late_dates.split(", ")
            num_dates = len(late_dates_list)
            if isinstance(self.late_dates, str):
                adjust_late_dates = [date.strip() for date in self.late_dates.split(',') if date.strip()]
            else:
                adjust_late_dates = []
            late_attendance_records = self.env['hr.attendance'].search([
                ('employee_id', '=', self.employee.id),
                ('check_in', '>=', min([datetime.strptime(date, '%d-%m-%Y') for date in adjust_late_dates])),
                ('check_in', '<=', max([datetime.strptime(date, '%d-%m-%Y') + timedelta(days=1) for date in adjust_late_dates])),
            ])
            if num_dates >= 3:
                leave_days = num_dates // 3
                holiday_status = self.env['hr.leave.type'].search([
                    ('name', '=', 'Casual Leave'),
                    ('company_id', '=', rec.company.id)
                ], limit=1)

                if holiday_status:
                    self.env['hr.leave'].create({
                        'employee_id': rec.employee.id,
                        'holiday_status_id': holiday_status.id,
                        'request_date_from': datetime.strptime(late_dates_list[0].strip(), "%d-%m-%Y"),
                        'request_date_to': datetime.strptime(late_dates_list[0].strip(), "%d-%m-%Y") + timedelta(
                            days=leave_days - 1),
                        'number_of_days': leave_days,
                        'state': 'validate',
                        'name': f"Late Adjust by these dates: {rec.late_dates}"
                    })

                rec.late_approve = True
                for record in late_attendance_records:
                    new_comment = f'Late adjusted by {", ".join(late_dates_list)}'
                    existing_comment = record.comment or ''
                    comment = f"{existing_comment}\n{new_comment}"
                    record.write({'late_adjusted': True, 'comment': comment})
                rec.state = 'validate'
