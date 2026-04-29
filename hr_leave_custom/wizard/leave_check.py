from odoo import models, fields, api
from datetime import timedelta, datetime


class LeaveCheck(models.TransientModel):
    _name = 'leave.check'
    _description = "Leave Check"

    employee = fields.Many2one('hr.employee', string="Employee", required=True)
    leave_check_line_ids = fields.One2many('leave.check.line', 'leave_check_line_id', string="line ids")

    @api.onchange('employee')
    def _onchange_employee(self):
        if self.employee:
            active_company_id = self.employee.company_id.id
            domain = {'domain': {'employee': [('company_id', '=', active_company_id)]}}
        else:
            domain = {'domain': {'employee': []}}
        return domain

    @api.onchange('employee')
    def onchange_employee(self):
        if self.employee:
            self.leave_check_line_ids.unlink()
            leave_check_lines = []
            # Calculate the start and end date of the current year
            current_year_start = fields.Date.today().replace(month=1, day=1)
            current_year_end = fields.Date.today().replace(month=12, day=31)

            # Define fixed allocations
            casual_leave_hours_full = 90
            sick_leave_hours_full = 126
            eligible_for_casual = False
            eligible_for_sick = False

            joining_date = self.employee.initial_employment_date
            today = fields.Date.today()

            # Calculate days employed with future date check
            if joining_date:
                if joining_date > today:
                    days_employed = 0
                else:
                    days_employed = (today - joining_date).days
            else:
                days_employed = 0

            # Check eligibility
            if days_employed >= 180:
                eligible_for_casual = True
                eligible_for_sick = True

            # Calculate pro-rated allocations for current year
            casual_leave_hours = 0
            sick_leave_hours = 0

            if joining_date and joining_date <= today:
                # Casual Leave Calculation
                if eligible_for_casual:
                    if joining_date <= current_year_end:
                        if joining_date > current_year_start:
                            # Employee joined during the current year
                            days_in_year = (current_year_end - joining_date).days + 1
                            print("days_in_year ", days_in_year)
                        else:
                            # Employee joined before or at the start of current year
                            days_in_year = (current_year_end - current_year_start).days + 1

                        casual_leave_hours = (days_in_year / 365) * casual_leave_hours_full
                        casual_leave_hours = round(casual_leave_hours, 2)
                    else:
                        casual_leave_hours = 0

                # Sick Leave Calculation
                if eligible_for_sick:
                    if joining_date <= current_year_end:
                        if joining_date > current_year_start:
                            # Employee joined during the current year
                            days_in_year = (current_year_end - joining_date).days + 1
                            print("days_in_year ", days_in_year)
                        else:
                            # Employee joined before or at the start of current year
                            days_in_year = (current_year_end - current_year_start).days + 1

                        sick_leave_hours = (days_in_year / 365) * sick_leave_hours_full
                        sick_leave_hours = round(sick_leave_hours, 2)
                    else:
                        sick_leave_hours = 0

            # search current year lieu leave available
            lieu_avialable = self.env['hr.attendance'].search_count([
                ('employee_id', '=', self.employee.id),
                ('check_in', '>=', current_year_start),
                ('check_out', '<=', current_year_end),
                ('emp_status', 'in', ['lieu', 'lieu_applied']),
                # ('lieu_adjusted', '=', False),
            ])
            lieu_hours = lieu_avialable * 9
            lieu_remain = self.env['hr.attendance'].search_count([
                ('employee_id', '=', self.employee.id),
                ('check_in', '>=', current_year_start),
                ('check_out', '<=', current_year_end),
                ('emp_status', 'in', ['lieu']),
                ('lieu_adjusted', '=', True),
            ])

            # Fetch Leave Records for the Current Year
            sick_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', current_year_start),
                ('date_to', '<=', current_year_end),
                ('holiday_status_id.name', '=', 'Sick Leave'),
            ])

            total_sick_leave_hours = 0
            for leave in sick_leave_records:
                # Check if it's an hourly leave request
                if leave.request_unit_hours:
                    # Use leave_hours for hourly requests
                    hours = leave.leave_hours
                else:
                    # Use number_of_hours_display for daily requests
                    hours = leave.number_of_hours_display
                total_sick_leave_hours += hours

            casual_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', current_year_start),
                ('date_to', '<=', current_year_end),
                ('holiday_status_id.name', '=', 'Casual Leave'),
            ])
            print(f"Found {len(casual_leave_records)} casual leave records:")

            total_casual_leave_hours = 0
            for leave in casual_leave_records:
                # Check if it's an hourly leave request
                if leave.request_unit_hours:
                    # Use leave_hours for hourly requests
                    hours = leave.leave_hours
                else:
                    # Use number_of_hours_display for daily requests
                    hours = leave.number_of_hours_display
                total_casual_leave_hours += hours

            lieu_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', current_year_start),
                ('date_to', '<=', current_year_end),
                ('holiday_status_id.name', '=', 'Lieu Leave'),
            ])

            earn_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', joining_date),
                ('date_to', '<=', fields.Date.today()),
                ('holiday_status_id.name', '=', 'Earn Leave'),
            ])

            total_lieu_leave_hours = sum(leave.number_of_hours_display for leave in lieu_leave_records)
            total_earned_leave_hours_taken = sum(leave.number_of_hours_display for leave in earn_leave_records)

            # Calculate Sick Leave based on employment duration
            if days_employed < 180:
                months_employed = days_employed // 30
                max_sick_hours = months_employed * 9  # 9 hours per month
                remaining_sick_hours = max(0, max_sick_hours - total_sick_leave_hours)
                leave_check_lines.append((0, 0, {
                    'leave_name': 'Sick Leave',
                    'allocated_amount': max_sick_hours,
                    'entertained': total_sick_leave_hours,
                    'balance': remaining_sick_hours,
                }))
            else:
                leave_check_lines.append((0, 0, {
                    'leave_name': 'Sick Leave',
                    'allocated_amount': sick_leave_hours,
                    'entertained': total_sick_leave_hours,
                    'balance': sick_leave_hours - total_sick_leave_hours,
                }))

            # Add Casual Leave if eligible based on probation period
            if eligible_for_casual:
                leave_check_lines.append((0, 0, {
                    'leave_name': 'Casual Leave',
                    'allocated_amount': casual_leave_hours,
                    'entertained': total_casual_leave_hours,
                    'balance': casual_leave_hours - total_casual_leave_hours,
                }))
            else:
                leave_check_lines.append((0, 0, {
                    'leave_name': 'Casual Leave',
                    'allocated_amount': 0,
                    'entertained': 0,
                    'balance': 0,  # Not eligible, balance set to 0
                }))

            # For Lieu Leave, assume 9 hours per record in the attendance model
            lieu_remain_hour = lieu_remain * 9
            balance = lieu_hours - (total_lieu_leave_hours + lieu_remain_hour)
            if balance < 0:
                balance = 0
            leave_check_lines.append((0, 0, {
                'leave_name': 'Lieu Leave',
                'allocated_amount': lieu_hours,  # Calculated based on attendance
                'entertained': total_lieu_leave_hours + lieu_remain_hour,
                'balance': balance,
            }))

            # Earned Leave Calculation
            earned_leave_config = self.env['earned.leave.config'].search([
                ('employee', '=', self.employee.id),
                ('company_id', '=', self.employee.company_id.id),
            ], limit=1)
            config_date_to = earned_leave_config.date_to if earned_leave_config else None
            set_value = earned_leave_config.set_value if earned_leave_config else 0
            earn_leave_type = self.env['hr.leave.type'].search([
                ('name', '=', 'Earn Leave'),
                ('company_id', '=', self.employee.company_id.id),
            ], limit=1)

            if earn_leave_type:
                attendance_records = self.env['hr.attendance'].search([
                    ('employee_id', '=', self.employee.id),
                    ('check_in', '>=', joining_date),
                    ('check_in', '<=', fields.Date.today()),  # Until today
                ])
                attendance_records_after_to_date = self.env['hr.attendance'].search([
                    ('employee_id', '=', self.employee.id),
                    ('check_in', '>=', config_date_to),
                    ('check_in', '<=', fields.Date.today()),  # Until today
                ])
                total_present_days = len(attendance_records)
                total_present_days_after_to_date = len(attendance_records_after_to_date)

                if config_date_to and set_value:
                    # If the config is still valid, use the set_value
                    total_earned_leave_hours_after_to_date = (total_present_days_after_to_date // 18) * 9
                    total_earned_leave_hours = set_value + total_earned_leave_hours_after_to_date
                else:
                    # If config expired, calculate earned leave based on attendance
                    total_earned_leave_hours = (total_present_days // 18) * 9  # Earned leave calculation

                leave_check_lines.append((0, 0, {
                    'leave_name': 'Earned Leave',
                    'allocated_amount': total_earned_leave_hours,
                    'entertained': total_earned_leave_hours_taken,
                    'balance': total_earned_leave_hours - total_earned_leave_hours_taken,
                }))

            self.leave_check_line_ids = leave_check_lines

    # @api.onchange('employee')
    # def onchange_employee(self):
    #     if self.employee:
    #         self.leave_check_line_ids.unlink()
    #         leave_check_lines = []
    #         # Calculate the start and end date of the current year
    #         current_year_start = fields.Date.today().replace(month=1, day=1)
    #         current_year_end = fields.Date.today().replace(month=12, day=31)
    #         # Define fixed allocations
    #         casual_leave_hours = 90
    #         max_sick_leave_hours = 126
    #         eligible_for_casual = False
    #         joining_date = self.employee.initial_employment_date
    #         days_employed = (fields.Date.today() - joining_date).days if joining_date else 0
    #         if days_employed >= 180:
    #             eligible_for_casual = True
    #         # search current year lieu leave available
    #         lieu_avialable = self.env['hr.attendance'].search_count([
    #             ('employee_id', '=', self.employee.id),
    #             ('check_in', '>=', current_year_start),
    #             ('check_out', '<=', current_year_end),
    #             ('emp_status', 'in', ['lieu', 'lieu_applied']),
    #             # ('lieu_adjusted', '=', False),
    #         ])
    #         lieu_hours = lieu_avialable * 9
    #         print("lieu_avialable ", lieu_avialable)
    #         # Fetch Leave Records for the Current Year
    #         sick_leave_records = self.env['hr.leave'].search([
    #             ('employee_id', '=', self.employee.id),
    #             ('state', '=', 'validate'),
    #             ('date_from', '>=', current_year_start),
    #             ('date_to', '<=', current_year_end),
    #             ('holiday_status_id.name', '=', 'Sick Leave'),
    #         ])
    #         total_sick_leave_hours = 0
    #         for leave in sick_leave_records:
    #             # Check if it's an hourly leave request
    #             if leave.request_unit_hours:
    #                 # Use leave_hours for hourly requests
    #                 hours = leave.leave_hours
    #             else:
    #                 # Use number_of_hours_display for daily requests
    #                 hours = leave.number_of_hours_display
    #
    #             total_sick_leave_hours += hours
    #         casual_leave_records = self.env['hr.leave'].search([
    #             ('employee_id', '=', self.employee.id),
    #             ('state', '=', 'validate'),
    #             ('date_from', '>=', current_year_start),
    #             ('date_to', '<=', current_year_end),
    #             ('holiday_status_id.name', '=', 'Casual Leave'),
    #         ])
    #         print(f"Found {len(casual_leave_records)} casual leave records:")
    #         total_casual_leave_hours = 0
    #         for leave in casual_leave_records:
    #             # Check if it's an hourly leave request
    #             if leave.request_unit_hours:
    #                 # Use leave_hours for hourly requests
    #                 hours = leave.leave_hours
    #             else:
    #                 # Use number_of_hours_display for daily requests
    #                 hours = leave.number_of_hours_display
    #
    #             total_casual_leave_hours += hours
    #         lieu_leave_records = self.env['hr.leave'].search([
    #             ('employee_id', '=', self.employee.id),
    #             ('state', '=', 'validate'),
    #             ('date_from', '>=', current_year_start),
    #             ('date_to', '<=', current_year_end),
    #             ('holiday_status_id.name', '=', 'Lieu Leave'),
    #         ])
    #         earn_leave_records = self.env['hr.leave'].search([
    #             ('employee_id', '=', self.employee.id),
    #             ('state', '=', 'validate'),
    #             ('date_from', '>=', joining_date),
    #             ('date_to', '<=', fields.Date.today()),
    #             ('holiday_status_id.name', '=', 'Earn Leave'),
    #         ])
    #         # Sum up the number_of_days from leave records
    #         # total_sick_leave_hours = sum(leave.number_of_hours_display for leave in sick_leave_records)
    #         # total_casual_leave_hours = sum(leave.number_of_hours_display for leave in casual_leave_records)
    #         total_lieu_leave_hours = sum(leave.number_of_hours_display for leave in lieu_leave_records)
    #         total_earned_leave_hours_taken = sum(leave.number_of_hours_display for leave in earn_leave_records)
    #         # Calculate Sick Leave based on employment duration
    #         if days_employed < 180:
    #             months_employed = days_employed // 30
    #             max_sick_hours = months_employed * 9  # 9 hours per month
    #             remaining_sick_hours = max(0, max_sick_hours - total_sick_leave_hours)
    #             leave_check_lines.append((0, 0, {
    #                 'leave_name': 'Sick Leave',
    #                 'allocated_amount': max_sick_hours,
    #                 'entertained': total_sick_leave_hours,
    #                 'balance': remaining_sick_hours,
    #             }))
    #         else:
    #             leave_check_lines.append((0, 0, {
    #                 'leave_name': 'Sick Leave',
    #                 'allocated_amount': max_sick_leave_hours,
    #                 'entertained': total_sick_leave_hours,
    #                 'balance': max_sick_leave_hours - total_sick_leave_hours,
    #             }))
    #         # Add Casual Leave if eligible based on probation period
    #         if eligible_for_casual:
    #             leave_check_lines.append((0, 0, {
    #                 'leave_name': 'Casual Leave',
    #                 'allocated_amount': casual_leave_hours,
    #                 'entertained': total_casual_leave_hours,
    #                 'balance': casual_leave_hours - total_casual_leave_hours,
    #             }))
    #         else:
    #             leave_check_lines.append((0, 0, {
    #                 'leave_name': 'Casual Leave',
    #                 'allocated_amount': 0,
    #                 'entertained': 0,
    #                 'balance': 0,  # Not eligible, balance set to 0
    #             }))
    #         # For Lieu Leave, assume 9 hours per record in the attendance model
    #         leave_check_lines.append((0, 0, {
    #             'leave_name': 'Lieu Leave',
    #             'allocated_amount': lieu_hours,  # Calculated based on attendance
    #             'entertained': total_lieu_leave_hours,
    #             'balance': lieu_hours - total_lieu_leave_hours,
    #         }))
    #         # Earned Leave Calculation
    #         earned_leave_config = self.env['earned.leave.config'].search([
    #             ('employee', '=', self.employee.id),
    #             ('company_id', '=', self.employee.company_id.id),
    #         ], limit=1)
    #         config_date_to = earned_leave_config.date_to if earned_leave_config else None
    #         set_value = earned_leave_config.set_value if earned_leave_config else 0
    #         earn_leave_type = self.env['hr.leave.type'].search([
    #             ('name', '=', 'Earn Leave'),
    #             ('company_id', '=', self.employee.company_id.id),
    #         ], limit=1)
    #         if earn_leave_type:
    #             attendance_records = self.env['hr.attendance'].search([
    #                 ('employee_id', '=', self.employee.id),
    #                 ('check_in', '>=', joining_date),
    #                 ('check_in', '<=', fields.Date.today()),  # Until today
    #             ])
    #             attendance_records_after_to_date = self.env['hr.attendance'].search([
    #                 ('employee_id', '=', self.employee.id),
    #                 ('check_in', '>=', config_date_to),
    #                 ('check_in', '<=', fields.Date.today()),  # Until today
    #             ])
    #             total_present_days = len(attendance_records)
    #             total_present_days_after_to_date = len(attendance_records_after_to_date)
    #             if config_date_to and set_value:
    #                 # If the config is still valid, use the set_value
    #                 total_earned_leave_hours_after_to_date = (total_present_days_after_to_date // 18) * 9
    #                 total_earned_leave_hours = set_value + total_earned_leave_hours_after_to_date
    #             else:
    #                 # If config expired, calculate earned leave based on attendance
    #                 total_earned_leave_hours = (total_present_days // 18) * 9  # Earned leave calculation
    #             leave_check_lines.append((0, 0, {
    #                 'leave_name': 'Earned Leave',
    #                 'allocated_amount': total_earned_leave_hours,
    #                 'entertained': total_earned_leave_hours_taken,
    #                 'balance': total_earned_leave_hours - total_earned_leave_hours_taken,
    #             }))
    #         self.leave_check_line_ids = leave_check_lines


class LeaveCheckLine(models.TransientModel):
    _name = 'leave.check.line'
    _description = "leave check line"

    leave_name = fields.Char(string="Leave")
    allocated_amount = fields.Float(string="Allocated Hours")
    entertained = fields.Float(string="Entertained Hours")
    balance = fields.Float(string="Balance Hours")
    leave_check_line_id = fields.Many2one('leave.check', string="line id")

