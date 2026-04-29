from odoo import fields, models, api
from datetime import datetime, timedelta
from odoo.exceptions import UserError


class LateDetailsWizard(models.TransientModel):
    _name = 'late.details.wizard'
    _description = "Late Details Wizard"

    employee = fields.Many2one('hr.employee', string="Employee", required=True,
                               )
    # default = lambda self: self.env.user.employee_ids and self.env.user.employee_ids[0].id or False,
    company = fields.Many2one('res.company', string="Company", required=True)
    late_dates = fields.Text(string="Dates")
    late_time = fields.Text(string="Late Times")
    late_reason = fields.Text(string="Reason", required=True)
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    month_name = fields.Char(string="Month Name")
    total_late = fields.Integer(string="Total Late")
    total_present = fields.Integer(string="Total Present")
    available_lieu_dates = fields.Text(string="Available Lieu")
    adjust_lieu_date = fields.Text(string="Adjust Lieu Dates")
    approve_mode = fields.Selection(
        [('approval', 'General Approval'), ('casual', 'Adjust CL'), ('lieu', 'Adjust Lieu'), ('relax', 'Relax Approval')], required=True,
        string="Approval Mode")
    late_dates_for_approve = fields.Text(string="Late Dates For Approve", required=True)
    late_times_for_approve = fields.Text(string="Late Times For Approve", required=True)


    @api.onchange('employee')
    def onchange_attendance_count(self):
        if self.employee:
            self.total_late = 0
            # formatted date
            fmt = '%Y-%m-%d'
            date_from = datetime.strptime(str(self.date_from), fmt)
            date_to = datetime.strptime(str(self.date_to), fmt)
            # between these two date calculate number of month name
            month_list = [datetime.strptime('%2.2d-%2.2d' % (year, month), '%Y-%m').strftime('%b-%Y')
                          for year in range(date_from.year, date_to.year + 1)
                          for month in range(date_from.month if year == date_to.year else 1,
                                             date_to.month + 1 if year == date_to.year else 13)]
            self.month_name = month_list
            # calculate attendance and late of an employee
            attendance = self.env['hr.attendance'].search(
                [('employee_id', '=', self.employee.id),
                 ('check_in', '>=', self.date_from),
                 ('check_in', '<=', self.date_to)])
            self.total_present = len(attendance)
            late_dates = []
            lates_times = []
            for rec in attendance:
                if rec.late_check_in > 0 and rec.late_approve == False and rec.late_adjusted == False:
                    late_dates.append(rec.check_in.strftime('%d-%m-%Y'))
                    lates_times.append(rec.check_in.strftime('%d-%m-%Y %H:%M'))
                    self.total_late += 1
            self.late_dates = ',  '.join(late_dates)
            self.late_time = ',  '.join(lates_times)
            current_year = datetime.now().year
            lieues = self.env['hr.attendance'].search([('employee_id', '=', self.employee.id),
                                                       ('emp_status', '=', 'lieu'),
                                                       ('lieu_adjusted', '=', False),
                                                       ('check_in', '>=', f'{current_year}-01-01 00:00:00'),
                                                       ('check_in', '<=', f'{current_year}-12-31 23:59:59'),
                                                       ])
            lieu_dates = []
            for lieu in lieues:
                lieu_dates.append(lieu.check_in.strftime('%d-%m-%Y'))
            self.available_lieu_dates = ', '.join(lieu_dates)

    # def apply_for_late_approval(self):
    #     # Search for existing late details for the employee within the date range
    #     existing_record = self.env['late.details'].search([
    #         ('employee', '=', self.employee.id),
    #         ('date_from', '=', self.date_from),
    #         ('date_to', '=', self.date_to),
    #         ('approve_mode', '=', self.approve_mode)
    #     ], limit=1)
    #     values = {
    #         'employee': self.employee.id,
    #         'company': self.company.id,
    #         'late_dates': self.late_dates_for_approve,
    #         'late_time': self.late_times_for_approve,
    #         'late_reason': self.late_reason,
    #         'date_from': self.date_from,
    #         'date_to': self.date_to,
    #         'approve_mode': self.approve_mode,
    #         'adjust_lieu_date': self.adjust_lieu_date,
    #         'late_approve': False,
    #         'state': 'draft'  # Initial state can be set as 'draft'
    #     }
    #     if existing_record:
    #         # Update the existing record
    #         existing_record.write(values)
    #     else:
    #         # Create a new record
    #         self.env['late.details'].create(values)
    #
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': 'Late Details',
    #         'view_mode': 'tree,form',
    #         'res_model': 'late.details',
    #         'domain': [('employee', '=', self.employee.id)],
    #         'context': {'default_employee': self.employee.id}
    #     }

    # def apply_for_late_approval(self):
    #     # Check if relax time is enabled for this employee and company
    #     relax_enabled = self.employee.relax_time and self.company.relax_time
    #     relax_duration = self.company.relax_time_duration if relax_enabled else 0
    #
    #     # Validate each date in late_dates_for_approve
    #     if relax_enabled and self.late_dates_for_approve:
    #         date_strings = [d.strip() for d in self.late_dates_for_approve.split(',') if d.strip()]
    #         invalid_dates = []
    #
    #         for date_str in date_strings:
    #             try:
    #                 # Parse the late date (format: dd-mm-yyyy)
    #                 late_date = datetime.strptime(date_str, '%d-%m-%Y').date()
    #                 previous_date = late_date - timedelta(days=1)
    #
    #                 # Check if previous day has attendance with sufficient check_out time
    #                 prev_day_attendance = self.env['hr.attendance'].search([
    #                     ('employee_id', '=', self.employee.id),
    #                     ('check_in', '>=', previous_date),
    #                     ('check_in', '<', previous_date + timedelta(days=1))
    #                 ], limit=1)
    #
    #                 if not prev_day_attendance or not prev_day_attendance.check_out:
    #                     invalid_dates.append(date_str)
    #                     continue
    #
    #                 # Calculate check_out time in hours
    #                 check_out_time = prev_day_attendance.check_out.time()
    #                 check_out_hour = check_out_time.hour + (check_out_time.minute / 60.0)
    #
    #                 if check_out_hour < relax_duration:
    #                     invalid_dates.append(date_str)
    #
    #             except ValueError:
    #                 invalid_dates.append(date_str)
    #
    #         if invalid_dates:
    #             raise UserError(
    #                 "The following dates don't meet relax time requirements because the previous day's "
    #                 "check-out time was before %02d:%02d or attendance doesn't exist: %s" % (
    #                     int(relax_duration),
    #                     int((relax_duration % 1) * 60),
    #                     ', '.join(invalid_dates)
    #                 )
    #             )
    #
    #     # Search for existing late details for the employee within the date range
    #     existing_record = self.env['late.details'].search([
    #         ('employee', '=', self.employee.id),
    #         ('date_from', '=', self.date_from),
    #         ('date_to', '=', self.date_to),
    #         ('approve_mode', '=', self.approve_mode)
    #     ], limit=1)
    #
    #     values = {
    #         'employee': self.employee.id,
    #         'company': self.company.id,
    #         'late_dates': self.late_dates_for_approve,
    #         'late_time': self.late_times_for_approve,
    #         'late_reason': self.late_reason,
    #         'date_from': self.date_from,
    #         'date_to': self.date_to,
    #         'approve_mode': self.approve_mode,
    #         'adjust_lieu_date': self.adjust_lieu_date,
    #         'late_approve': False,
    #         'state': 'draft'
    #     }
    #
    #     if existing_record:
    #         existing_record.write(values)
    #     else:
    #         self.env['late.details'].create(values)
    #
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': 'Late Details',
    #         'view_mode': 'tree,form',
    #         'res_model': 'late.details',
    #         'domain': [('employee', '=', self.employee.id)],
    #         'context': {'default_employee': self.employee.id}
    #     }

    def apply_for_late_approval(self):
        """Apply for late approval with rules depending on approval mode"""
        # --- New validation for lieu date count matching with 3:1 ratio ---
        if self.approve_mode in ['lieu']:
            # Count late dates that need approval
            late_dates_count = len([d.strip() for d in self.late_dates_for_approve.split(',') if d.strip()])

            # Count lieu dates provided for adjustment
            lieu_dates_count = len(
                [d.strip() for d in self.adjust_lieu_date.split(',') if d.strip()]) if self.adjust_lieu_date else 0

            # Calculate required lieu dates based on 3:1 ratio
            required_lieu_dates = (late_dates_count + 2) // 3  # Ceiling division: 3 late dates = 1 lieu, 4-6 = 2 lieu, etc.
            # Validate that lieu dates count matches the required ratio
            if lieu_dates_count != required_lieu_dates:
                raise UserError(
                    "Invalid number of Lieu dates. For %s Late date(s), you need exactly %s Lieu date(s) "
                    "(ratio: 3 Late dates = 1 Lieu date)." % (
                        late_dates_count, required_lieu_dates
                    )
                )

        relax_enabled = self.employee.relax_time and self.company.relax_time
        relax_duration = self.company.relax_time_duration if relax_enabled else 0

        # --- Relax Rule Check ---
        # Only validate relax rule if mode is approval or relax
        if self.approve_mode in ['approval', 'relax'] and relax_enabled and self.late_dates_for_approve:
            date_strings = [d.strip() for d in self.late_dates_for_approve.split(',') if d.strip()]
            invalid_dates = []

            for date_str in date_strings:
                try:
                    # Parse the late date (format: dd-mm-yyyy)
                    late_date = datetime.strptime(date_str, '%d-%m-%Y').date()
                    previous_date = late_date - timedelta(days=1)

                    # Check if previous day has attendance with sufficient check_out time
                    prev_day_attendance = self.env['hr.attendance'].search([
                        ('employee_id', '=', self.employee.id),
                        ('check_in', '>=', previous_date),
                        ('check_in', '<', previous_date + timedelta(days=1))
                    ], limit=1)

                    if not prev_day_attendance or not prev_day_attendance.check_out:
                        invalid_dates.append(date_str)
                        continue

                    # Calculate check_out time in hours
                    check_out_time = prev_day_attendance.check_out.time()
                    check_out_hour = check_out_time.hour + (check_out_time.minute / 60.0)

                    if check_out_hour < relax_duration:
                        invalid_dates.append(date_str)

                except ValueError:
                    invalid_dates.append(date_str)

            if invalid_dates:
                raise UserError(
                    "The following dates don't meet relax time requirements because the previous day's "
                    "check-out time was before %02d:%02d or attendance doesn't exist: %s" % (
                        int(relax_duration),
                        int((relax_duration % 1) * 60),
                        ', '.join(invalid_dates)
                    )
                )

        # --- Casual Leave Rule ---
        if self.approve_mode == 'casual':
            # Check if employee has enough CL balance
            cl_leave_type = self.env['hr.leave.type'].search([('code', '=', 'CL')], limit=1)
            if cl_leave_type:
                cl_allocated = self.env['hr.leave.allocation'].search([
                    ('employee_id', '=', self.employee.id),
                    ('holiday_status_id', '=', cl_leave_type.id),
                    ('state', '=', 'validate')
                ])
                total_allocated = sum(cl_allocated.mapped('number_of_days'))
                taken = self.env['hr.leave'].search([
                    ('employee_id', '=', self.employee.id),
                    ('holiday_status_id', '=', cl_leave_type.id),
                    ('state', '=', 'validate')
                ])
                total_taken = sum(taken.mapped('number_of_days'))
                balance = total_allocated - total_taken

                late_days = len([d.strip() for d in self.late_dates_for_approve.split(',') if d.strip()])
                required_cl_days = (late_days + 2) // 3  # Ceiling division
                if required_cl_days > balance:
                    raise UserError(
                        "Not enough Casual Leave balance to adjust %s late days. "
                        "Required: %s CL day(s) (3 late days = 1 CL day), Available: %s" % (
                            late_days, required_cl_days, balance
                        )
                    )

        # --- Lieu Rule ---
        if self.approve_mode == 'lieu':
            current_year = datetime.now().year
            lieues = self.env['hr.attendance'].search([
                ('employee_id', '=', self.employee.id),
                ('emp_status', '=', 'lieu'),
                ('lieu_adjusted', '=', False),
                ('check_in', '>=', f'{current_year}-01-01 00:00:00'),
                ('check_in', '<=', f'{current_year}-12-31 23:59:59'),
            ])
            if not lieues:
                raise UserError("No available Lieu dates found for this employee to adjust.")

            if not self.adjust_lieu_date:
                raise UserError("Please select which Lieu dates you want to adjust.")

        # --- Save or Update Late Details ---
        existing_record = self.env['late.details'].search([
            ('employee', '=', self.employee.id),
            ('date_from', '=', self.date_from),
            ('date_to', '=', self.date_to),
            ('approve_mode', '=', self.approve_mode)
        ], limit=1)

        values = {
            'employee': self.employee.id,
            'company': self.company.id,
            'late_dates': self.late_dates_for_approve,
            'late_time': self.late_times_for_approve,
            'late_reason': self.late_reason,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'approve_mode': self.approve_mode,
            'adjust_lieu_date': self.adjust_lieu_date,
            'late_approve': False,
            'state': 'draft'
        }

        if existing_record:
            existing_record.write(values)
        else:
            self.env['late.details'].create(values)

        return {
            'type': 'ir.actions.act_window',
            'name': 'Late Details',
            'view_mode': 'tree,form',
            'res_model': 'late.details',
            'domain': [('employee', '=', self.employee.id)],
            'context': {'default_employee': self.employee.id}
        }
