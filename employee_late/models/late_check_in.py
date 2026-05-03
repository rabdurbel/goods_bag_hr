from math import floor

# from addons.hw_drivers.controllers.driver import printers
from odoo import models, fields, api, _
from datetime import datetime, timedelta, date
from pytz import timezone, UTC, utc
import pytz
from odoo.exceptions import ValidationError


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    custom_check_in = fields.Datetime(string="Check-In", compute="_compute_modified_times", store=True)
    custom_check_out = fields.Datetime(string="Check-Out", compute="_compute_modified_times", store=True)
    late_check_in = fields.Integer(string="Late Check-in(Minutes)", compute="get_late_minutes")
    late_comment = fields.Char(string="Late Reason")
    late_approve = fields.Boolean(default=False, string="Late Approve")
    late_adjusted = fields.Boolean(default=False, string="Late Adjusted")
    lieu_adjust = fields.Selection([('half', 'Half'), ('full', 'Full')], string="Lieu Status")
    lieu_adjusted = fields.Boolean(default=False, string="Lieu Adjusted")
    emp_status = fields.Selection(
        [('travel', 'Travel'), ('lieu', 'Lieu'), ('lieu_applied', 'Lieu Applied'), ('overtime', 'Overtime'),
         ('absent', 'Absent')], string="Status")
    comment = fields.Char(string="Comment")
    ot_hour = fields.Float(string="OT", compute="_compute_ot_hour")
    attendance_status = fields.Selection([
        ('manual', 'Manul'),
        ('device', 'Device'),
        ('leave', 'Leave'),
        ('travel', 'Travel'),
        ('lieu', 'Lieu')
    ], string="Attendance Status", default='device')
    shift_present = fields.Boolean(string="Shift Attendance", default=False)
    shift_start = fields.Datetime(string="Scheduled Shift Start")
    shift_end = fields.Datetime(string="Scheduled Shift End")

    # @api.depends('custom_check_out', 'employee_id.resource_calendar_id.attendance_ids')
    # def _compute_ot_hour(self):
    #     for record in self:
    #         ot_hours = 0
    #         if record.check_out and record.employee_id:
    #             # Get the employee's working schedule
    #             calendar = record.employee_id.resource_calendar_id
    #             if calendar:
    #                 # Find the latest `hour_to` for the day of the week
    #                 check_out_day = record.check_out.weekday()
    #                 print('check_out_day', check_out_day)
    #                 work_hours = calendar.attendance_ids.filtered(lambda a: int(a.dayofweek) == check_out_day)
    #                 if work_hours:
    #                     max_hour_to = max(work_hours.mapped('hour_to'))
    #                     # Convert `hour_to` to a datetime for comparison
    #                     day_start = record.check_out.replace(hour=0, minute=0, second=0, microsecond=0)
    #                     scheduled_end_time = day_start + timedelta(hours=max_hour_to)
    #                     # Calculate OT if `custom_check_out` exceeds scheduled `hour_to`
    #                     if record.check_out > scheduled_end_time:
    #                         ot_delta = record.check_out - scheduled_end_time
    #                         ot_hours = ot_delta.total_seconds() / 3600.0  # Convert seconds to hours
    #                 else:
    #                     # If no work schedule is found for that day, consider the full duration as OT
    #                     total_duration = record.check_out - record.check_in
    #                     ot_hours = total_duration.total_seconds() / 3600.0
    #         record.ot_hour = ot_hours

    def _get_weekend_days(self, contract):
        """Return a list of weekend days based on the contract."""
        weekend_days = []
        if contract.friday:
            weekend_days.append(4)  # Friday
        if contract.saturday:
            weekend_days.append(5)  # Saturday
        if contract.sunday:
            weekend_days.append(6)  # Sunday
        if contract.monday:
            weekend_days.append(0)  # Monday
        if contract.tuesday:
            weekend_days.append(1)  # Tuesday
        if contract.wednesday:
            weekend_days.append(2)  # Wednesday
        if contract.thursday:
            weekend_days.append(3)  # Thursday
        return weekend_days

    def _calculate_weekend_ot(self, record, check_out_day, weekend_days):
        """Calculate OT for weekend days."""
        if check_out_day in weekend_days:
            hours = int(record.worked_hours)
            total_hours = hours - 1
            if total_hours < 0:
                total_hours = 0
            return total_hours
        return 0

    def _calculate_public_holiday_ot(self, record):
        """
        Calculate OT hours for public holidays based on the resource.calendar.leaves model.
        """
        holiday_leaves = self.env['resource.calendar.leaves'].search([
            ('leave_type', 'in', ['public', 'executive']),
            ('company_id', '=', record.employee_id.company_id.id),
            ('resource_id', '=', False),
            ('date_from', '<=', record.check_in),
            ('date_to', '>=', record.check_in)
        ])
        if holiday_leaves:
            # Entire working duration is considered OT if it's a public holiday
            ot_hours = record.worked_hours - 1
            return ot_hours
        return 0

    # commented for roja
    # @api.depends('custom_check_out', 'employee_id.resource_calendar_id.attendance_ids', 'employee_id')
    # def _compute_ot_hour(self):
    #     for record in self:
    #         ot_hours = 0
    #         if record.check_out and record.employee_id:
    #             public_holiday_ot = self._calculate_public_holiday_ot(record)
    #             if public_holiday_ot:
    #                 ot_hours += public_holiday_ot  # Add public holiday OT
    #             else:
    #                 check_out_day = record.check_out.weekday()
    #                 # Get the employee's assigned shift within the date range
    #                 assigned_shift = self.env['work.shift.assign'].search([
    #                     ('employee_shift_id', '=', record.employee_id.id),
    #                     ('date_from', '<=', record.check_in.date()),
    #                     ('date_to', '>=', record.check_in.date())
    #                 ], limit=1)
    #
    #                 if assigned_shift and assigned_shift.shift_name:
    #                     # Use shift times if an assigned shift is found
    #                     shift_start_time = assigned_shift.shift_name.shift_start_time
    #                     shift_end_time = assigned_shift.shift_name.shift_end_time
    #
    #                     # Define the shift's start and end time based on check-in day
    #                     day_start = record.check_in.replace(hour=0, minute=0, second=0, microsecond=0)
    #                     scheduled_start_time = day_start + timedelta(hours=shift_start_time)
    #                     scheduled_end_time = day_start + timedelta(hours=shift_end_time)
    #
    #                     # Calculate OT if `custom_check_out` exceeds shift's `shift_end_time`
    #                     if record.check_out > scheduled_end_time:
    #                         ot_delta = record.check_out - scheduled_end_time
    #                         ot_hours = ot_delta.total_seconds() / 3600.0  # Convert seconds to hours
    #                         if ot_hours < 0:
    #                             ot_hours = 0
    #
    #                 else:
    #                     # Fallback to the employee's regular calendar if no shift is found
    #                     contract = record.employee_id.contract_id
    #                     if contract:
    #                         weekend_days = self._get_weekend_days(contract)
    #                         ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
    #                         if ot_hours:
    #                             record.ot_hour = ot_hours
    #                             continue  # Skip further calculations for weekends
    #                     calendar = record.employee_id.resource_calendar_id
    #                     if calendar:
    #                         # Find the latest `hour_to` for the day of the week
    #                         check_out_day = record.check_out.weekday()
    #                         work_hours = calendar.attendance_ids.filtered(lambda a: int(a.dayofweek) == check_out_day)
    #                         if work_hours:
    #                             max_hour_to = max(work_hours.mapped('hour_to'))
    #                             day_start = record.check_out.replace(hour=0, minute=0, second=0, microsecond=0)
    #                             scheduled_end_time = day_start + timedelta(hours=max_hour_to)
    #                             # Calculate OT if `custom_check_out` exceeds scheduled `hour_to`
    #                             if record.check_out > scheduled_end_time:
    #                                 ot_delta = record.check_out - scheduled_end_time
    #                                 ot_hours = ot_delta.total_seconds() / 3600.0  # Convert seconds to hours
    #                                 if ot_hours < 0:
    #                                     ot_hours = 0
    #                         else:
    #                             # If no work schedule is found for that day, consider the full duration as OT
    #                             total_duration = record.check_out - record.check_in
    #                             ot_hours = total_duration.total_seconds() / 3600.0
    #                             if ot_hours < 0:
    #                                 ot_hours = 0
    #         # Handle special case for OT hours less than 1
    #         if ot_hours < 1:
    #             ot_hours = 0
    #         else:
    #             # Round OT hours to the nearest 0.5 increment
    #             ot_hours = floor(ot_hours * 2) / 2
    #         record.ot_hour = ot_hours

    # commented for normal time
    ####----------New update code for roja time ot deduct 30 minutes for BEFL -------#


    @api.depends('custom_check_out', 'employee_id.resource_calendar_id.attendance_ids', 'employee_id')
    def _compute_ot_hour(self):
        for record in self:
            ot_hours = 0

            if not record.check_out or not record.employee_id:
                record.ot_hour = 0
                continue

            #  PUBLIC HOLIDAY
            public_holiday_ot = self._calculate_public_holiday_ot(record)
            if public_holiday_ot:
                record.ot_hour = floor(public_holiday_ot * 2) / 2
                continue

            check_out = record.check_out
            check_in = record.check_in
            check_out_day = check_out.weekday()
            company = record.employee_id.company_id


            # OT ELIGIBILITY

            company_name = company.name or ''
            is_ot_eligible_company = (
                    'Bay Emporium Ltd.-Factory Unit (Worker)' in company_name or
                    'Bay Emporium Ltd.-Factory Unit' in company_name
            )
            is_employee_ot_eligible = record.employee_id.ot_eligible or False


            #  CUSTOM OUT PUNCH

            custom_out = self.env['custom.out.punch.time'].search([
                ('date_from', '<=', check_out.date()),
                ('date_to', '>=', check_out.date()),
                ('company', '=', company.id)
            ], limit=1)

            if custom_out:
                out_time = custom_out.out_punch_time
                hours = int(out_time)
                minutes = int((out_time - hours) * 60)

                scheduled_end = check_out.replace(hour=hours, minute=minutes, second=0, microsecond=0)

                if check_out > scheduled_end:
                    ot_hours = (check_out - scheduled_end).total_seconds() / 3600.0

                    # BREAK DEDUCTION
                    if is_ot_eligible_company and is_employee_ot_eligible:
                        break_start = check_out.replace(hour=18, minute=0, second=0, microsecond=0)
                        break_end = check_out.replace(hour=18, minute=30, second=0, microsecond=0)

                        overlap_start = max(scheduled_end, break_start)
                        overlap_end = min(check_out, break_end)

                        if overlap_start < overlap_end:
                            ot_hours -= (overlap_end - overlap_start).total_seconds() / 3600.0

                record.ot_hour = self._round_ot(ot_hours)
                continue


            # SHIFT ASSIGNMENT
            assigned_shift = self.env['work.shift.assign'].search([
                ('employee_shift_id', '=', record.employee_id.id),
                ('date_from', '<=', check_in.date()),
                ('date_to', '>=', check_in.date())
            ], limit=1)

            if assigned_shift and assigned_shift.shift_name:
                shift = assigned_shift.shift_name

                day_start = check_in.replace(hour=0, minute=0, second=0, microsecond=0)
                scheduled_end = day_start + timedelta(hours=shift.shift_end_time)

                #  NIGHT SHIFT FIX
                if shift.shift_end_time <= shift.shift_start_time:
                    scheduled_end += timedelta(days=1)

                if check_out > scheduled_end:
                    ot_hours = (check_out - scheduled_end).total_seconds() / 3600.0

                record.ot_hour = self._round_ot(ot_hours)
                continue

            # WEEKEND

            contract = record.employee_id.contract_id
            if contract:
                weekend_days = self._get_weekend_days(contract)
                ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
                if ot_hours:
                    record.ot_hour = self._round_ot(ot_hours)
                    continue


            # CALENDAR
            calendar = record.employee_id.resource_calendar_id
            if calendar:
                work_hours = calendar.attendance_ids.filtered(
                    lambda a: int(a.dayofweek) == check_out_day
                )

                if work_hours:
                    max_hour_to = max(work_hours.mapped('hour_to'))
                    day_start = check_out.replace(hour=0, minute=0, second=0, microsecond=0)
                    scheduled_end = day_start + timedelta(hours=max_hour_to)

                    if check_out > scheduled_end:
                        ot_hours = (check_out - scheduled_end).total_seconds() / 3600.0
                else:
                    ot_hours = (check_out - check_in).total_seconds() / 3600.0

            record.ot_hour = self._round_ot(ot_hours)


    #  HELPER FUNCTION

    def _round_ot(self, ot):
        if ot < 1:
            return 0
        return floor(ot * 2) / 2

    # @api.depends('custom_check_out', 'employee_id.resource_calendar_id.attendance_ids', 'employee_id')
    # def _compute_ot_hour(self):
    #     for record in self:
    #         ot_hours = 0
    #
    #         if record.check_out and record.employee_id:
    #
    #             public_holiday_ot = self._calculate_public_holiday_ot(record)
    #             if public_holiday_ot:
    #                 ot_hours += public_holiday_ot
    #
    #             else:
    #                 check_out_day = record.check_out.weekday()
    #                 company_id = record.employee_id.company_id.id
    #
    #                 company_name = record.employee_id.company_id.name or ''
    #                 is_ot_eligible_company = any([
    #                     'Bay Emporium Ltd.-Factory Unit (Worker)' in company_name,
    #                     'Bay Emporium Ltd.-Factory Unit' in company_name
    #                 ])
    #
    #                 is_employee_ot_eligible = record.employee_id.ot_eligible or False
    #
    #                 # ==========================
    #                 # CUSTOM OUT PUNCH
    #                 # ==========================
    #                 custom_out_punch_time = self.env['custom.out.punch.time'].search([
    #                     ('date_from', '<=', record.check_out.date()),
    #                     ('date_to', '>=', record.check_out.date()),
    #                     ('company', '=', company_id)
    #                 ], limit=1)
    #
    #                 if custom_out_punch_time:
    #
    #                     out_punch_time = custom_out_punch_time.out_punch_time
    #                     hours = int(out_punch_time)
    #                     minutes = int((out_punch_time - hours) * 60)
    #
    #                     scheduled_end_time = record.check_out.replace(
    #                         hour=hours, minute=minutes, second=0, microsecond=0
    #                     )
    #
    #                     if record.check_out > scheduled_end_time:
    #                         ot_delta = record.check_out - scheduled_end_time
    #                         ot_hours = ot_delta.total_seconds() / 3600.0
    #
    #                         #  BREAK TIME DEDUCTION
    #                         if is_ot_eligible_company and is_employee_ot_eligible and ot_hours > 0:
    #                             break_start = record.check_out.replace(hour=18, minute=0, second=0, microsecond=0)
    #                             break_end = record.check_out.replace(hour=18, minute=30, second=0, microsecond=0)
    #
    #                             overlap_start = max(scheduled_end_time, break_start)
    #                             overlap_end = min(record.check_out, break_end)
    #
    #                             if overlap_start < overlap_end:
    #                                 break_duration = (overlap_end - overlap_start).total_seconds() / 3600.0
    #                                 ot_hours -= break_duration
    #
    #                             if ot_hours < 0:
    #                                 ot_hours = 0
    #
    #                 else:
    #                     # ==========================
    #                     #  SHIFT ASSIGNMENT
    #                     # ==========================
    #                     assigned_shift = self.env['work.shift.assign'].search([
    #                         ('employee_shift_id', '=', record.employee_id.id),
    #                         ('date_from', '<=', record.check_in.date()),
    #                         ('date_to', '>=', record.check_in.date())
    #                     ], limit=1)
    #
    #                     if assigned_shift and assigned_shift.shift_name:
    #
    #                         shift_start_time = assigned_shift.shift_name.shift_start_time
    #                         shift_end_time = assigned_shift.shift_name.shift_end_time
    #
    #                         day_start = record.check_in.replace(hour=0, minute=0, second=0, microsecond=0)
    #
    #                         scheduled_start_time = day_start + timedelta(hours=shift_start_time)
    #                         scheduled_end_time = day_start + timedelta(hours=shift_end_time)
    #
    #                         # ==========================================
    #                         #  FIX: NIGHT SHIFT HANDLE
    #                         # ==========================================
    #                         if shift_end_time <= shift_start_time:
    #                             scheduled_end_time += timedelta(days=1)
    #
    #                         # ==========================================
    #                         # OT CALCULATION
    #                         # ==========================================
    #                         if record.check_out > scheduled_end_time:
    #                             ot_delta = record.check_out - scheduled_end_time
    #                             ot_hours = ot_delta.total_seconds() / 3600.0
    #
    #                     else:
    #                         # ==========================
    #                         # WEEKEND
    #                         # ==========================
    #                         contract = record.employee_id.contract_id
    #                         if contract:
    #                             weekend_days = self._get_weekend_days(contract)
    #                             ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
    #                             if ot_hours:
    #                                 record.ot_hour = ot_hours
    #                                 continue
    #
    #                         # ==========================
    #                         #  CALENDAR
    #                         # ==========================
    #                         calendar = record.employee_id.resource_calendar_id
    #                         if calendar:
    #                             work_hours = calendar.attendance_ids.filtered(
    #                                 lambda a: int(a.dayofweek) == check_out_day
    #                             )
    #
    #                             if work_hours:
    #                                 max_hour_to = max(work_hours.mapped('hour_to'))
    #
    #                                 day_start = record.check_out.replace(
    #                                     hour=0, minute=0, second=0, microsecond=0
    #                                 )
    #                                 scheduled_end_time = day_start + timedelta(hours=max_hour_to)
    #
    #                                 if record.check_out > scheduled_end_time:
    #                                     ot_delta = record.check_out - scheduled_end_time
    #                                     ot_hours = ot_delta.total_seconds() / 3600.0
    #                             else:
    #                                 total_duration = record.check_out - record.check_in
    #                                 ot_hours = total_duration.total_seconds() / 3600.0
    #                                 record.ot_hour = ot_hours
    #                                 continue
    #
    #         if ot_hours < 1:
    #             ot_hours = 0
    #         else:
    #             ot_hours = floor(ot_hours * 2) / 2
    #
    #         record.ot_hour = ot_hours

    # @api.depends('custom_check_out', 'employee_id.resource_calendar_id.attendance_ids', 'employee_id')
    # def _compute_ot_hour(self):
    #     for record in self:
    #         ot_hours = 0
    #         if record.check_out and record.employee_id:
    #             public_holiday_ot = self._calculate_public_holiday_ot(record)
    #             if public_holiday_ot:
    #                 ot_hours += public_holiday_ot  # Add public holiday OT
    #             else:
    #                 check_out_day = record.check_out.weekday()
    #                 company_id = record.employee_id.company_id.id
    #
    #                 # Check if employee is OT eligible based on company and employee's ot_eligible field
    #                 company_name = record.employee_id.company_id.name or ''
    #                 is_ot_eligible_company = any([
    #                     'Bay Emporium Ltd.-Factory Unit (Worker)' in company_name,
    #                     'Bay Emporium Ltd.-Factory Unit' in company_name
    #                 ])
    #
    #                 # Check if employee has ot_eligible = True
    #                 is_employee_ot_eligible = record.employee_id.ot_eligible or False
    #
    #                 # Check if there is a custom out-punch time for the check-out date
    #                 custom_out_punch_time = self.env['custom.out.punch.time'].search([
    #                     ('date_from', '<=', record.check_out.date()),
    #                     ('date_to', '>=', record.check_out.date()),
    #                     ('company', '=', company_id)
    #                 ], limit=1)
    #
    #                 if custom_out_punch_time:
    #                     # Use the custom out-punch time
    #                     out_punch_time = custom_out_punch_time.out_punch_time
    #                     hours = int(out_punch_time)
    #                     minutes = int((out_punch_time - hours) * 60)
    #                     scheduled_end_time = record.check_out.replace(hour=hours, minute=minutes, second=0,
    #                                                                   microsecond=0)
    #
    #                     # Calculate OT if `custom_check_out` exceeds scheduled end time
    #                     if record.check_out > scheduled_end_time:
    #                         ot_delta = record.check_out - scheduled_end_time
    #                         ot_hours = ot_delta.total_seconds() / 3600.0  # Convert seconds to hours
    #
    #                         # Apply break time deduction ONLY for custom_out_punch_time
    #                         # and when both company and employee are OT eligible
    #                         if is_ot_eligible_company and is_employee_ot_eligible and ot_hours > 0:
    #                             # Break time is from 18:00 to 18:30 (6:00 PM to 6:30 PM)
    #                             # Create datetime objects for break start and end on the same day
    #                             break_start = record.check_out.replace(hour=18, minute=0, second=0, microsecond=0)
    #                             break_end = record.check_out.replace(hour=18, minute=30, second=0, microsecond=0)
    #
    #                             # OT period is from scheduled_end_time to actual check_out
    #                             ot_start = scheduled_end_time
    #                             ot_end = record.check_out
    #
    #                             # Calculate overlap between OT period and break time
    #                             overlap_start = max(ot_start, break_start)
    #                             overlap_end = min(ot_end, break_end)
    #
    #                             # If there is overlap, subtract break time from OT
    #                             if overlap_start < overlap_end:
    #                                 break_duration = (overlap_end - overlap_start).total_seconds() / 3600.0
    #                                 ot_hours -= break_duration
    #
    #                             # Ensure OT hours don't go negative
    #                             if ot_hours < 0:
    #                                 ot_hours = 0
    #                 else:
    #                     # Get the employee's assigned shift within the date range
    #                     assigned_shift = self.env['work.shift.assign'].search([
    #                         ('employee_shift_id', '=', record.employee_id.id),
    #                         ('date_from', '<=', record.check_in.date()),
    #                         ('date_to', '>=', record.check_in.date())
    #                     ], limit=1)
    #
    #                     if assigned_shift and assigned_shift.shift_name:
    #                         # Use shift times if an assigned shift is found
    #                         shift_start_time = assigned_shift.shift_name.shift_start_time
    #                         shift_end_time = assigned_shift.shift_name.shift_end_time
    #
    #                         # Define the shift's start and end time based on check-in day
    #                         day_start = record.check_in.replace(hour=0, minute=0, second=0, microsecond=0)
    #                         scheduled_start_time = day_start + timedelta(hours=shift_start_time)
    #                         scheduled_end_time = day_start + timedelta(hours=shift_end_time)
    #
    #                         # Calculate OT for shift assignment
    #                         if record.check_out > scheduled_end_time:
    #                             ot_delta = record.check_out - scheduled_end_time
    #                             ot_hours = ot_delta.total_seconds() / 3600.0
    #                     else:
    #                         # Fallback to the employee's regular calendar if no shift is found
    #                         contract = record.employee_id.contract_id
    #                         if contract:
    #                             weekend_days = self._get_weekend_days(contract)
    #                             ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
    #                             if ot_hours:
    #                                 record.ot_hour = ot_hours
    #                                 continue  # Skip further calculations for weekends
    #                         calendar = record.employee_id.resource_calendar_id
    #                         if calendar:
    #                             # Find the latest `hour_to` for the day of the week
    #                             work_hours = calendar.attendance_ids.filtered(
    #                                 lambda a: int(a.dayofweek) == check_out_day)
    #                             if work_hours:
    #                                 max_hour_to = max(work_hours.mapped('hour_to'))
    #                                 day_start = record.check_out.replace(hour=0, minute=0, second=0, microsecond=0)
    #                                 scheduled_end_time = day_start + timedelta(hours=max_hour_to)
    #
    #                                 # Calculate OT for regular calendar
    #                                 if record.check_out > scheduled_end_time:
    #                                     ot_delta = record.check_out - scheduled_end_time
    #                                     ot_hours = ot_delta.total_seconds() / 3600.0
    #                             else:
    #                                 # If no work schedule is found for that day, consider the full duration as OT
    #                                 total_duration = record.check_out - record.check_in
    #                                 ot_hours = total_duration.total_seconds() / 3600.0
    #                                 record.ot_hour = ot_hours
    #                                 continue
    #
    #         # Handle special case for OT hours less than 1
    #         if ot_hours < 1:
    #             ot_hours = 0
    #         else:
    #             # Round OT hours to the nearest 0.5 increment
    #             ot_hours = floor(ot_hours * 2) / 2
    #         record.ot_hour = ot_hours
    #
    #
    #         ####-----------END ------------###

    # pervious code for roja time
    # @api.depends('custom_check_out', 'employee_id.resource_calendar_id.attendance_ids', 'employee_id')
    # def _compute_ot_hour(self):
    #     for record in self:
    #         ot_hours = 0
    #         if record.check_out and record.employee_id:
    #             public_holiday_ot = self._calculate_public_holiday_ot(record)
    #             if public_holiday_ot:
    #                 ot_hours += public_holiday_ot  # Add public holiday OT
    #             else:
    #                 check_out_day = record.check_out.weekday()
    #                 company_id = record.employee_id.company_id.id
    #
    #                 # Check if there is a custom out-punch time for the check-out date
    #                 custom_out_punch_time = self.env['custom.out.punch.time'].search([
    #                     ('date_from', '<=', record.check_out.date()),
    #                     ('date_to', '>=', record.check_out.date()),
    #                     ('company', '=', company_id)
    #                 ], limit=1)
    #
    #                 if custom_out_punch_time:
    #                     # Use the custom out-punch time
    #                     out_punch_time = custom_out_punch_time.out_punch_time
    #                     hours = int(out_punch_time)
    #                     minutes = int((out_punch_time - hours) * 60)
    #                     scheduled_end_time = record.check_out.replace(hour=hours, minute=minutes, second=0,
    #                                                                   microsecond=0)
    #                 else:
    #                     # Get the employee's assigned shift within the date range
    #                     assigned_shift = self.env['work.shift.assign'].search([
    #                         ('employee_shift_id', '=', record.employee_id.id),
    #                         ('date_from', '<=', record.check_in.date()),
    #                         ('date_to', '>=', record.check_in.date())
    #                     ], limit=1)
    #
    #                     if assigned_shift and assigned_shift.shift_name:
    #                         # Use shift times if an assigned shift is found
    #                         shift_start_time = assigned_shift.shift_name.shift_start_time
    #                         shift_end_time = assigned_shift.shift_name.shift_end_time
    #
    #                         # Define the shift's start and end time based on check-in day
    #                         day_start = record.check_in.replace(hour=0, minute=0, second=0, microsecond=0)
    #                         scheduled_start_time = day_start + timedelta(hours=shift_start_time)
    #                         scheduled_end_time = day_start + timedelta(hours=shift_end_time)
    #                     else:
    #                         # Fallback to the employee's regular calendar if no shift is found
    #                         contract = record.employee_id.contract_id
    #                         if contract:
    #                             weekend_days = self._get_weekend_days(contract)
    #                             ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
    #                             if ot_hours:
    #                                 record.ot_hour = ot_hours
    #                                 continue  # Skip further calculations for weekends
    #                         calendar = record.employee_id.resource_calendar_id
    #                         if calendar:
    #                             # Find the latest `hour_to` for the day of the week
    #                             work_hours = calendar.attendance_ids.filtered(
    #                                 lambda a: int(a.dayofweek) == check_out_day)
    #                             if work_hours:
    #                                 max_hour_to = max(work_hours.mapped('hour_to'))
    #                                 day_start = record.check_out.replace(hour=0, minute=0, second=0, microsecond=0)
    #                                 scheduled_end_time = day_start + timedelta(hours=max_hour_to)
    #                             else:
    #                                 # If no work schedule is found for that day, consider the full duration as OT
    #                                 total_duration = record.check_out - record.check_in
    #                                 ot_hours = total_duration.total_seconds() / 3600.0
    #                                 record.ot_hour = ot_hours
    #                                 continue
    #
    #                 # Calculate OT if `custom_check_out` exceeds scheduled end time
    #                 if record.check_out > scheduled_end_time:
    #                     ot_delta = record.check_out - scheduled_end_time
    #                     ot_hours = ot_delta.total_seconds() / 3600.0  # Convert seconds to hours
    #
    #         # Handle special case for OT hours less than 1
    #         if ot_hours < 1:
    #             ot_hours = 0
    #         else:
    #             # Round OT hours to the nearest 0.5 increment
    #             ot_hours = floor(ot_hours * 2) / 2
    #         record.ot_hour = ot_hours

    @api.model
    def recompute_ot_for_existing_records(self):
        # Find all hr.attendance records with non-empty check-in and check-out times
        attendances = self.search([('check_in', '!=', False), ('check_out', '!=', False)])
        attendances._compute_ot_hour()

    @api.depends('check_in', 'check_out', 'custom_check_in', 'custom_check_out')
    def _compute_modified_times(self):
        for attendance in self:
            if attendance.custom_check_in:
                attendance.check_in = attendance.custom_check_in + timedelta(hours=6)
            if attendance.custom_check_out:
                attendance.check_out = attendance.custom_check_out + timedelta(hours=6)

            if attendance.check_in:
                attendance.custom_check_in = attendance.check_in - timedelta(hours=6)
            else:
                attendance.custom_check_in = False
            if attendance.check_out:
                attendance.custom_check_out = attendance.check_out - timedelta(hours=6)
            else:
                attendance.custom_check_out = False

    # if day is holiday then it is applicable for lieu or overtime if general day then not eligible for lieu
    # @api.depends('check_in', 'emp_status')
    # def onchange_day_check_for_lieu(self):
    #     for rec in self:
    #         if rec.employee_id.contract_id.friday and rec.check_in.strftime("%A") == 'Friday':
    #             rec.emp_status = 'lieu'
    #         elif rec.employee_id.contract_id.saturday and rec.check_in.strftime("%A") == 'Saturday':
    #             rec.emp_status = 'lieu'
    #         elif (rec.employee_id.contract_id.friday and rec.check_in.strftime("%A") != 'Friday') or (rec.employee_id.contract_id.saturday and rec.check_in.strftime("%A") != 'Saturday'):
    #             if rec.emp_status == 'lieu':
    #                 raise ValidationError(_("You can take lieu only your holiday !!!, This is your general day duty man!!!!"))
    def _is_public_holiday(self, check_in_date, company_id):
        """
        Check if the given check_in_date is a public holiday for the company.
        """
        return self.env['resource.calendar.leaves'].search_count([
            ('leave_type', 'in', ['public', 'executive']),
            ('company_id', '=', company_id),
            ('resource_id', '=', False),
            ('date_from', '<=', check_in_date),
            ('date_to', '>=', check_in_date)
        ]) > 0

    # commented for roja time
    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         if rec.shift_present:
    #             rec.late_check_in = 0
    #             continue
    #         rec.late_check_in = 0.0
    #         if rec.check_in and rec.emp_status != 'lieu':
    #             company_id = rec.employee_id.company_id.id
    #             company_name = rec.employee_id.company_id.name
    #             # Check if it's a public holiday
    #             if self._is_public_holiday(rec.check_in, company_id):
    #                 rec.late_check_in = 0
    #                 continue
    #             # ✅ Step 2: Check against AbsentStart rule
    #             absent_rule = self.env['absent.start'].search([('company', '=', company_id)], limit=1)
    #             if absent_rule:
    #                 absent_time = '{0:02.0f}:{1:02.0f}'.format(*divmod(absent_rule.time * 60, 60))
    #                 absent_start_time = datetime.strptime(absent_time, "%H:%M").time()
    #                 check_in_time = rec.check_in.time()
    #                 if check_in_time > absent_start_time:
    #                     rec.comment = "Time is over for present day"
    #                     rec.emp_status = 'absent'
    #                     rec.write({
    #                         'emp_status': 'absent',
    #                     })
    #                     continue
    #             # Static check-in time (08:00)
    #             static_check_in_time = datetime.strptime("08:00", "%H:%M").time()
    #             week_day = rec.check_in.weekday()  # Get the weekday of custom_check_in
    #             employee = rec.employee_id
    #             if employee.contract_id:
    #                 if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                     rec.late_check_in = 0
    #                     continue
    #                 work_schedule = employee.contract_id.resource_calendar_id
    #                 for schedule in work_schedule.attendance_ids.filtered(
    #                         lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'):
    #                     work_from = schedule.hour_from
    #                     work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                     custom_check_in_time = rec.check_in.time()
    #                     start_time = datetime.strptime(work_from_str, "%H:%M").time()
    #                     # Check if company is Bay Emporium Ltd.-Factory Unit (Worker)
    #                     if company_name == "Bay Emporium Ltd.-Factory Unit (Worker)":
    #                         # No grace period for this company - late from exact start time
    #                         if custom_check_in_time > start_time:
    #                             late_duration = (datetime.combine(datetime.today(), custom_check_in_time) -
    #                                              datetime.combine(datetime.today(), start_time))
    #                             rec.late_check_in = late_duration.total_seconds() / 60
    #                         else:
    #                             rec.late_check_in = 0
    #                     else:
    #                         # Calculate grace period end (start_time + 15 minutes)
    #                         grace_end = (datetime.combine(datetime.today(), start_time) +
    #                                      timedelta(minutes=15)).time()
    #                         # Only calculate late minutes if check-in is after grace period
    #                         if custom_check_in_time > grace_end:
    #                             late_duration = (datetime.combine(datetime.today(), custom_check_in_time) -
    #                                              datetime.combine(datetime.today(), grace_end))
    #                             rec.late_check_in = late_duration.total_seconds() / 60
    #                         else:
    #                             rec.late_check_in = 0
    #                     if rec.emp_status == 'lieu':
    #                         rec.late_check_in = 0
    # t1 = timedelta(hours=custom_check_in_time.hour, minutes=custom_check_in_time.minute)
    # t2 = timedelta(hours=start_time.hour, minutes=start_time.minute)
    # if custom_check_in_time > start_time:
    #     late_duration = t1 - t2
    #     rec.late_check_in = late_duration.total_seconds() / 60
    # if rec.emp_status == 'lieu':
    #     rec.late_check_in = 0

    # commented for normal time
    ## new update code for all time time

    @api.depends('check_in', 'emp_status')
    def get_late_minutes(self):
        for rec in self:
            if rec.shift_present:
                rec.late_check_in = 0
                continue
            rec.late_check_in = 0.0
            company_id = rec.employee_id.company_id.id
            company_name = rec.employee_id.company_id.name

            if rec.check_in and rec.emp_status != 'lieu':

                # Check if it's a public holiday
                if self._is_public_holiday(rec.check_in, company_id):
                    rec.late_check_in = 0
                    continue

                # ✅ Check AbsentStart rule with department condition
                absent_rule = self.env['absent.start'].search([('company', '=', company_id)], limit=1)
                if absent_rule:
                    # Check if employee belongs to 'IT & MIS - BAY' department and company is 'Bay Emporium Ltd.'
                    department_name = rec.employee_id.department_id.id if rec.employee_id.department_id else False
                    # print('Department Name:..............', department_name)

                    # Get absent time string
                    if company_name == 'Bay Emporium Ltd.' and department_name == 33:
                        # Special absent time 10:30 for this specific department
                        absent_time_str = "10:30"  # String format
                    else:
                        # Regular absent time from the rule (could be float or string)
                        absent_time_value = absent_rule.time

                        # Convert to string if it's float
                        if isinstance(absent_time_value, float):
                            hours = int(absent_time_value)
                            minutes = int((absent_time_value - hours) * 60)
                            absent_time_str = f"{hours:02d}:{minutes:02d}"
                        else:
                            absent_time_str = str(absent_time_value)

                    # Convert string time to time object
                    try:
                        absent_start_time = datetime.strptime(absent_time_str, "%H:%M").time()
                        check_in_time = rec.check_in.time()

                        if check_in_time > absent_start_time:
                            rec.comment = "Time is over for present day"
                            rec.emp_status = 'absent'
                            rec.write({
                                'emp_status': 'absent',
                            })
                    except ValueError as e:
                        print(f"Error parsing absent time {absent_time_str}: {e}")
                        # Fallback or continue
                        pass

                # Check for custom punch time
                custom_punch_time = self.env['custom.in.punch.time'].search([
                    ('date_from', '<=', rec.check_in.date()),
                    ('date_to', '>=', rec.check_in.date()),
                    ('company', '=', company_id)
                ], limit=1)

                expected_time = None
                is_custom_punch = False

                if custom_punch_time:
                    is_custom_punch = True
                    in_punch_time = custom_punch_time.in_punch_time
                    hours = int(in_punch_time)
                    minutes = int((in_punch_time - hours) * 60)
                    expected_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
                    # print(f"Custom Punch Date: {rec.check_in.date()}, Expected Time: {expected_time}")
                else:
                    week_day = rec.check_in.weekday()
                    employee = rec.employee_id

                    if not employee.contract_id:
                        continue

                    if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
                        rec.late_check_in = 0
                        continue

                    work_schedule = employee.contract_id.resource_calendar_id
                    morning_schedule = work_schedule.attendance_ids.filtered(
                        lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
                    )

                    if morning_schedule:
                        work_from = morning_schedule[0].hour_from
                        work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
                        expected_time = datetime.strptime(work_from_str, "%H:%M").time()
                        # print(f"Regular Date: {rec.check_in.date()}, Expected Time: {expected_time}")

                # Calculate late minutes
                if expected_time:
                    check_in_datetime = rec.check_in
                    check_in_time = check_in_datetime.time()

                    if is_custom_punch:
                        if check_in_time > expected_time:
                            t1 = check_in_datetime
                            t2 = datetime.combine(check_in_datetime.date(), expected_time)
                            late_duration = t1 - t2
                            rec.late_check_in = late_duration.total_seconds() / 60
                            # print(
                            #     f"Custom Late: Check-in {check_in_time}, Expected {expected_time}, Late: {rec.late_check_in}")
                    else:
                        expected_datetime = datetime.combine(check_in_datetime.date(), expected_time)
                        expected_with_grace = expected_datetime + timedelta(minutes=15)

                        # print(f"Check-in: {check_in_datetime}")
                        # print(f"Expected: {expected_datetime}")
                        # print(f"Expected with grace: {expected_with_grace}")

                        if check_in_datetime > expected_with_grace:
                            late_duration = check_in_datetime - expected_with_grace
                            rec.late_check_in = late_duration.total_seconds() / 60
                            # print(f"Late Minutes: {rec.late_check_in}")
                        else:
                            # print("Not late")
                            rec.late_check_in = 0.0

    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         if rec.shift_present:
    #             rec.late_check_in = 0
    #             continue
    #         rec.late_check_in = 0.0
    #         company_id = rec.employee_id.company_id.id
    #         company_name = rec.employee_id.company_id.name
    #
    #         if rec.check_in and rec.emp_status != 'lieu':
    #
    #             # Check if it's a public holiday
    #             if self._is_public_holiday(rec.check_in, company_id):
    #                 rec.late_check_in = 0
    #                 continue
    #
    #             # ✅ Check AbsentStart rule with department condition
    #             absent_rule = self.env['absent.start'].search([('company', '=', company_id)], limit=1)
    #             if absent_rule:
    #                 # Check if employee belongs to 'IT & MIS - BAY' department and company is 'Bay Emporium Ltd.'
    #                 department_name = rec.employee_id.department_id.name if rec.employee_id.department_id else False
    #
    #                 # Get absent time string
    #                 if company_name == 'Bay Emporium Ltd.' and department_name == 'IT & MIS - BAY':
    #                     # Special absent time 10:30 for this specific department
    #                     absent_time_str = "10:30"  # String format
    #                 else:
    #                     # Regular absent time from the rule (assuming it's stored as string like "09:30")
    #                     absent_time_str = absent_rule.time  # Direct string from field
    #
    #                 # Convert string time to time object
    #                 try:
    #                     absent_start_time = datetime.strptime(absent_time_str, "%H:%M").time()
    #                     check_in_time = rec.check_in.time()
    #
    #                     if check_in_time > absent_start_time:
    #                         rec.comment = "Time is over for present day"
    #                         rec.emp_status = 'absent'
    #                         rec.write({
    #                             'emp_status': 'absent',
    #                         })
    #                 except ValueError as e:
    #                     print(f"Error parsing absent time {absent_time_str}: {e}")
    #                     # Fallback or continue
    #                     pass
    #
    #             # Rest of your code remains same...
    #             custom_punch_time = self.env['custom.in.punch.time'].search([
    #                 ('date_from', '<=', rec.check_in.date()),
    #                 ('date_to', '>=', rec.check_in.date()),
    #                 ('company', '=', company_id)
    #             ], limit=1)
    #
    #             expected_time = None
    #             is_custom_punch = False
    #
    #             if custom_punch_time:
    #                 is_custom_punch = True
    #                 in_punch_time = custom_punch_time.in_punch_time
    #                 hours = int(in_punch_time)
    #                 minutes = int((in_punch_time - hours) * 60)
    #                 expected_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
    #                 print(f"Custom Punch Date: {rec.check_in.date()}, Expected Time: {expected_time}")
    #             else:
    #                 week_day = rec.check_in.weekday()
    #                 employee = rec.employee_id
    #
    #                 if not employee.contract_id:
    #                     continue
    #
    #                 if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                     rec.late_check_in = 0
    #                     continue
    #
    #                 work_schedule = employee.contract_id.resource_calendar_id
    #                 morning_schedule = work_schedule.attendance_ids.filtered(
    #                     lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
    #                 )
    #
    #                 if morning_schedule:
    #                     work_from = morning_schedule[0].hour_from
    #                     work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                     expected_time = datetime.strptime(work_from_str, "%H:%M").time()
    #                     print(f"Regular Date: {rec.check_in.date()}, Expected Time: {expected_time}")
    #
    #             # Calculate late minutes
    #             if expected_time:
    #                 check_in_datetime = rec.check_in
    #                 check_in_time = check_in_datetime.time()
    #
    #                 if is_custom_punch:
    #                     if check_in_time > expected_time:
    #                         t1 = check_in_datetime
    #                         t2 = datetime.combine(check_in_datetime.date(), expected_time)
    #                         late_duration = t1 - t2
    #                         rec.late_check_in = late_duration.total_seconds() / 60
    #                         print(
    #                             f"Custom Late: Check-in {check_in_time}, Expected {expected_time}, Late: {rec.late_check_in}")
    #                 else:
    #                     expected_datetime = datetime.combine(check_in_datetime.date(), expected_time)
    #                     expected_with_grace = expected_datetime + timedelta(minutes=15)
    #
    #                     print(f"Check-in: {check_in_datetime}")
    #                     print(f"Expected: {expected_datetime}")
    #                     print(f"Expected with grace: {expected_with_grace}")
    #
    #                     if check_in_datetime > expected_with_grace:
    #                         late_duration = check_in_datetime - expected_with_grace
    #                         rec.late_check_in = late_duration.total_seconds() / 60
    #                         print(f"Late Minutes: {rec.late_check_in}")
    #                     else:
    #                         print("Not late")
    #                         rec.late_check_in = 0.0

    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         if rec.shift_present:
    #             rec.late_check_in = 0
    #             continue
    #         rec.late_check_in = 0.0
    #         company_id = rec.employee_id.company_id.id
    #         company_name = rec.employee_id.company_id.name
    #         if rec.check_in and rec.emp_status != 'lieu':
    #
    #             # Check if it's a public holiday
    #             if self._is_public_holiday(rec.check_in, company_id):
    #                 rec.late_check_in = 0
    #                 continue
    #             # ✅ Step 2: Check against AbsentStart rule
    #         absent_rule = self.env['absent.start'].search([('company', '=', company_id)], limit=1)
    #         if absent_rule:
    #             absent_time = '{0:02.0f}:{1:02.0f}'.format(*divmod(absent_rule.time * 60, 60))
    #             absent_start_time = datetime.strptime(absent_time, "%H:%M").time()
    #             check_in_time = rec.check_in.time()
    #             if check_in_time > absent_start_time:
    #                 rec.comment = "Time is over for present day"
    #                 rec.emp_status = 'absent'
    #                 rec.write({
    #                     'emp_status': 'absent',
    #                 })
    #
    #         # কাস্টম পাঞ্চ সময় চেক
    #         custom_punch_time = self.env['custom.in.punch.time'].search([
    #             ('date_from', '<=', rec.check_in.date()),
    #             ('date_to', '>=', rec.check_in.date()),
    #             ('company', '=', company_id)
    #         ], limit=1)
    #
    #         expected_time = None
    #         is_custom_punch = False
    #
    #         if custom_punch_time:
    #             # কাস্টম পাঞ্চ সময় ব্যবহার
    #             is_custom_punch = True
    #             in_punch_time = custom_punch_time.in_punch_time
    #             hours = int(in_punch_time)
    #             minutes = int((in_punch_time - hours) * 60)
    #             expected_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
    #
    #             # ডিবাগের জন্য প্রিন্ট
    #             print(f"Custom Punch Date: {rec.check_in.date()}, Expected Time: {expected_time}")
    #         else:
    #             # নিয়মিত কাজের সময় বের করুন
    #             week_day = rec.check_in.weekday()
    #             employee = rec.employee_id
    #
    #             if not employee.contract_id:
    #                 continue
    #
    #             # ছুটির দিন চেক
    #             if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                 rec.late_check_in = 0
    #                 continue
    #
    #             work_schedule = employee.contract_id.resource_calendar_id
    #             morning_schedule = work_schedule.attendance_ids.filtered(
    #                 lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
    #             )
    #
    #             if morning_schedule:
    #                 work_from = morning_schedule[0].hour_from
    #                 work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                 expected_time = datetime.strptime(work_from_str, "%H:%M").time()
    #
    #                 # ডিবাগের জন্য প্রিন্ট
    #                 print(f"Regular Date: {rec.check_in.date()}, Expected Time: {expected_time}")
    #
    #         # লেট মিনিট গণনা
    #         if expected_time:
    #             check_in_datetime = rec.check_in
    #             check_in_time = check_in_datetime.time()
    #
    #             if is_custom_punch:
    #                 # কাস্টম পাঞ্চ: exact time compare
    #                 if check_in_time > expected_time:
    #                     t1 = check_in_datetime
    #                     t2 = datetime.combine(check_in_datetime.date(), expected_time)
    #                     late_duration = t1 - t2
    #                     rec.late_check_in = late_duration.total_seconds() / 60
    #                     print(
    #                         f"Custom Late: Check-in {check_in_time}, Expected {expected_time}, Late: {rec.late_check_in}")
    #             else:
    #                 # নিয়মিত শিডিউল: 15 মিনিট গ্রেস টাইম যোগ করুন
    #                 expected_datetime = datetime.combine(check_in_datetime.date(), expected_time)
    #                 expected_with_grace = expected_datetime + timedelta(minutes=15)
    #
    #                 # ডিবাগের জন্য প্রিন্ট
    #                 print(f"Check-in: {check_in_datetime}")
    #                 print(f"Expected: {expected_datetime}")
    #                 print(f"Expected with grace: {expected_with_grace}")
    #
    #                 if check_in_datetime > expected_with_grace:
    #                     late_duration = check_in_datetime - expected_with_grace
    #                     rec.late_check_in = late_duration.total_seconds() / 60
    #                     print(f"Late Minutes: {rec.late_check_in}")
    #                 else:
    #                     print("Not late")
    #                     rec.late_check_in = 0.0
    #
    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         if rec.shift_present:
    #             rec.late_check_in = 0
    #             continue
    #         rec.late_check_in = 0.0
    #         company_id = rec.employee_id.company_id.id
    #         company_name = rec.employee_id.company_id.name
    #         if rec.check_in and rec.emp_status != 'lieu':
    #
    #
    #                     # Check if it's a public holiday
    #             if self._is_public_holiday(rec.check_in, company_id):
    #                 rec.late_check_in = 0
    #                 continue
    #             # ✅ Step 2: Check against AbsentStart rule
    #         absent_rule = self.env['absent.start'].search([('company', '=', company_id)], limit=1)
    #         if absent_rule:
    #             absent_time = '{0:02.0f}:{1:02.0f}'.format(*divmod(absent_rule.time * 60, 60))
    #             absent_start_time = datetime.strptime(absent_time, "%H:%M").time()
    #             check_in_time = rec.check_in.time()
    #             if check_in_time > absent_start_time:
    #                 rec.comment = "Time is over for present day"
    #                 rec.emp_status = 'absent'
    #                 rec.write({
    #                         'emp_status': 'absent',
    #                         })
    #                 continue
    #         # rec.late_check_in = 0.0
    #         #
    #         # if not (rec.check_in and rec.emp_status != 'lieu'):
    #         #     continue
    #         #
    #         # company_id = rec.employee_id.company_id.id
    #         #
    #         # # পাবলিক হলিডে চেক
    #         # if self._is_public_holiday(rec.check_in, company_id):
    #         #     rec.late_check_in = 0
    #         #     continue
    #
    #         # কাস্টম পাঞ্চ সময় চেক
    #         custom_punch_time = self.env['custom.in.punch.time'].search([
    #             ('date_from', '<=', rec.check_in.date()),
    #             ('date_to', '>=', rec.check_in.date()),
    #             ('company', '=', company_id)
    #         ], limit=1)
    #
    #         expected_time = None
    #         is_custom_punch = False
    #
    #         if custom_punch_time:
    #             # কাস্টম পাঞ্চ সময় ব্যবহার
    #             is_custom_punch = True
    #             in_punch_time = custom_punch_time.in_punch_time
    #             hours = int(in_punch_time)
    #             minutes = int((in_punch_time - hours) * 60)
    #             expected_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
    #
    #             # ডিবাগের জন্য প্রিন্ট
    #             print(f"Custom Punch Date: {rec.check_in.date()}, Expected Time: {expected_time}")
    #         else:
    #             # নিয়মিত কাজের সময় বের করুন
    #             week_day = rec.check_in.weekday()
    #             employee = rec.employee_id
    #
    #             if not employee.contract_id:
    #                 continue
    #
    #             # ছুটির দিন চেক
    #             if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                 rec.late_check_in = 0
    #                 continue
    #
    #             work_schedule = employee.contract_id.resource_calendar_id
    #             morning_schedule = work_schedule.attendance_ids.filtered(
    #                 lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
    #             )
    #
    #             if morning_schedule:
    #                 work_from = morning_schedule[0].hour_from
    #                 work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                 expected_time = datetime.strptime(work_from_str, "%H:%M").time()
    #
    #                 # ডিবাগের জন্য প্রিন্ট
    #                 print(f"Regular Date: {rec.check_in.date()}, Expected Time: {expected_time}")
    #
    #         # লেট মিনিট গণনা
    #         if expected_time:
    #             check_in_datetime = rec.check_in
    #             check_in_time = check_in_datetime.time()
    #
    #             if is_custom_punch:
    #                 # কাস্টম পাঞ্চ: exact time compare
    #                 if check_in_time > expected_time:
    #                     t1 = check_in_datetime
    #                     t2 = datetime.combine(check_in_datetime.date(), expected_time)
    #                     late_duration = t1 - t2
    #                     rec.late_check_in = late_duration.total_seconds() / 60
    #                     print(
    #                         f"Custom Late: Check-in {check_in_time}, Expected {expected_time}, Late: {rec.late_check_in}")
    #             else:
    #                 # নিয়মিত শিডিউল: 15 মিনিট গ্রেস টাইম যোগ করুন
    #                 expected_datetime = datetime.combine(check_in_datetime.date(), expected_time)
    #                 expected_with_grace = expected_datetime + timedelta(minutes=15)
    #
    #                 # ডিবাগের জন্য প্রিন্ট
    #                 print(f"Check-in: {check_in_datetime}")
    #                 print(f"Expected: {expected_datetime}")
    #                 print(f"Expected with grace: {expected_with_grace}")
    #
    #                 if check_in_datetime > expected_with_grace:
    #                     late_duration = check_in_datetime - expected_with_grace
    #                     rec.late_check_in = late_duration.total_seconds() / 60
    #                     print(f"Late Minutes: {rec.late_check_in}")
    #                 else:
    #                     print("Not late")
    #                     rec.late_check_in = 0.0

    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         rec.late_check_in = 0.0
    #
    #         if not (rec.check_in and rec.emp_status != 'lieu'):
    #             continue
    #
    #         company_id = rec.employee_id.company_id.id
    #
    #         # পাবলিক হলিডে চেক
    #         if self._is_public_holiday(rec.check_in, company_id):
    #             rec.late_check_in = 0
    #             continue
    #
    #         # কাস্টম পাঞ্চ সময় চেক
    #         custom_punch_time = self.env['custom.in.punch.time'].search([
    #             ('date_from', '<=', rec.check_in.date()),
    #             ('date_to', '>=', rec.check_in.date()),
    #             ('company', '=', company_id)
    #         ], limit=1)
    #
    #         expected_time = None
    #         is_custom_punch = False
    #
    #         if custom_punch_time:
    #             # কাস্টম পাঞ্চ সময় ব্যবহার (কোনো গ্রেস টাইম নেই)
    #             is_custom_punch = True
    #             in_punch_time = custom_punch_time.in_punch_time
    #             hours = int(in_punch_time)
    #             minutes = int((in_punch_time - hours) * 60)
    #             expected_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
    #         else:
    #             # নিয়মিত কাজের সময় বের করুন (15 মিনিট গ্রেস টাইম প্রযোজ্য)
    #             week_day = rec.check_in.weekday()
    #             employee = rec.employee_id
    #
    #             if not employee.contract_id:
    #                 continue
    #
    #             # ছুটির দিন চেক
    #             if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                 rec.late_check_in = 0
    #                 continue
    #
    #             work_schedule = employee.contract_id.resource_calendar_id
    #             morning_schedule = work_schedule.attendance_ids.filtered(
    #                 lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
    #             )
    #
    #             if morning_schedule:
    #                 work_from = morning_schedule[0].hour_from
    #                 work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                 expected_time = datetime.strptime(work_from_str, "%H:%M").time()
    #
    #         # লেট মিনিট গণনা
    #         if expected_time:
    #             check_in_time = rec.check_in.time()
    #
    #             # কাস্টম পাঞ্চ হলে exact time compare, না হলে 15 মিনিট গ্রেস টাইম যোগ করুন
    #             if is_custom_punch:
    #                 # কাস্টম পাঞ্চ: exact time compare
    #                 if check_in_time > expected_time:
    #                     t1 = timedelta(hours=check_in_time.hour, minutes=check_in_time.minute)
    #                     t2 = timedelta(hours=expected_time.hour, minutes=expected_time.minute)
    #                     late_duration = t1 - t2
    #                     rec.late_check_in = late_duration.total_seconds() / 60
    #             else:
    #                 # নিয়মিত শিডিউল: 15 মিনিট গ্রেস টাইম যোগ করুন
    #                 # expected_time এর সাথে 15 মিনিট যোগ করুন
    #                 grace_time = timedelta(minutes=15)
    #                 expected_with_grace = (datetime.combine(datetime.today(), expected_time) + grace_time).time()
    #
    #                 if check_in_time > expected_with_grace:
    #                     t1 = timedelta(hours=check_in_time.hour, minutes=check_in_time.minute)
    #                     t2 = timedelta(hours=expected_with_grace.hour, minutes=expected_with_grace.minute)
    #                     late_duration = t1 - t2
    #                     rec.late_check_in = late_duration.total_seconds() / 60

    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         rec.late_check_in = 0.0
    #
    #         if not (rec.check_in and rec.emp_status != 'lieu'):
    #             continue
    #
    #         company_id = rec.employee_id.company_id.id
    #
    #         # পাবলিক হলিডে চেক
    #         if self._is_public_holiday(rec.check_in, company_id):
    #             rec.late_check_in = 0
    #             continue
    #
    #         # কাস্টম পাঞ্চ সময় চেক
    #         custom_punch_time = self.env['custom.in.punch.time'].search([
    #             ('date_from', '<=', rec.check_in.date()),
    #             ('date_to', '>=', rec.check_in.date()),
    #             ('company', '=', company_id)
    #         ], limit=1)
    #
    #         expected_time = None
    #
    #         if custom_punch_time:
    #             # কাস্টম পাঞ্চ সময় ব্যবহার
    #             in_punch_time = custom_punch_time.in_punch_time
    #             hours = int(in_punch_time)
    #             minutes = int((in_punch_time - hours) * 60)
    #             expected_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
    #         else:
    #             # নিয়মিত কাজের সময় বের করুন
    #             week_day = rec.check_in.weekday()
    #             employee = rec.employee_id
    #
    #             if not employee.contract_id:
    #                 continue
    #
    #             # ছুটির দিন চেক
    #             if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                 rec.late_check_in = 0
    #                 continue
    #
    #             work_schedule = employee.contract_id.resource_calendar_id
    #             morning_schedule = work_schedule.attendance_ids.filtered(
    #                 lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
    #             )
    #
    #             if morning_schedule:
    #                 work_from = morning_schedule[0].hour_from
    #                 work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                 expected_time = datetime.strptime(work_from_str, "%H:%M").time()
    #
    #         # লেট মিনিট গণনা
    #         if expected_time:
    #             check_in_time = rec.check_in.time()
    #             if check_in_time > expected_time:
    #                 t1 = timedelta(hours=check_in_time.hour, minutes=check_in_time.minute)
    #                 t2 = timedelta(hours=expected_time.hour, minutes=expected_time.minute)
    #                 late_duration = t1 - t2
    #                 rec.late_check_in = late_duration.total_seconds() / 60

    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         rec.late_check_in = 0.0
    #         if rec.check_in and rec.emp_status != 'lieu':
    #             company_id = rec.employee_id.company_id.id
    #             # Check if it's a public holiday
    #             if self._is_public_holiday(rec.check_in, company_id):
    #                 rec.late_check_in = 0
    #                 continue
    #             # Check if there is a custom in-punch time for the check-in date
    #             custom_punch_time = self.env['custom.in.punch.time'].search([
    #                 ('date_from', '<=', rec.check_in.date()),
    #                 ('date_to', '>=', rec.check_in.date()),
    #                 ('company', '=', company_id)
    #             ], limit=1)
    #
    #             if custom_punch_time:
    #                 # Use the custom in-punch time
    #                 in_punch_time = custom_punch_time.in_punch_time
    #                 hours = int(in_punch_time)
    #                 minutes = int((in_punch_time - hours) * 60)
    #                 custom_check_in_time = datetime.strptime(f"{hours:02}:{minutes:02}", "%H:%M").time()
    #             else:
    #                 # Use the static check-in time (08:00)
    #                 custom_check_in_time = datetime.strptime("08:00", "%H:%M").time()
    #
    #             week_day = rec.check_in.weekday()  # Get the weekday of custom_check_in
    #             employee = rec.employee_id
    #
    #             if employee.contract_id:
    #                 if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
    #                     rec.late_check_in = 0
    #                     continue
    #
    #                 work_schedule = employee.contract_id.resource_calendar_id
    #                 for schedule in work_schedule.attendance_ids.filtered(
    #                         lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'):
    #                     work_from = schedule.hour_from
    #                     work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                     start_time = datetime.strptime(work_from_str, "%H:%M").time()
    #
    #                     t1 = timedelta(hours=custom_check_in_time.hour, minutes=custom_check_in_time.minute)
    #                     t2 = timedelta(hours=start_time.hour, minutes=start_time.minute)
    #
    #                     if custom_check_in_time > start_time:
    #                         late_duration = t1 - t2
    #                         rec.late_check_in = late_duration.total_seconds() / 60
    #
    #                     if rec.emp_status == 'lieu':
    #                         rec.late_check_in = 0

    # testing purpose will test
    # @api.depends('check_in', 'emp_status')
    # def get_late_minutes(self):
    #     for rec in self:
    #         rec.late_check_in = 0.0  # Default to no late check-in
    #         if rec.check_in and rec.emp_status != 'lieu':
    #             employee = rec.employee_id
    #             custom_check_in_time = rec.check_in.time()
    #
    #             # Check if the employee has an assigned shift for the check-in date
    #             assigned_shift = self.env['work.shift.assign'].search([
    #                 ('employee_shift_id', '=', employee.id),
    #                 ('date_from', '<=', rec.check_in.date()),
    #                 ('date_to', '>=', rec.check_in.date())
    #             ], limit=1)
    #
    #             if assigned_shift and assigned_shift.shift_name:
    #                 # Use shift start time if an assigned shift is found
    #                 shift_start_time = assigned_shift.shift_name.shift_start_time
    #                 start_time = (datetime.min + timedelta(hours=shift_start_time)).time()
    #             else:
    #                 # Fallback to the employee’s regular work schedule in their contract
    #                 week_day = rec.check_in.weekday()  # Get the weekday of check-in
    #                 if employee.contract_id:
    #                     work_schedule = employee.contract_id.resource_calendar_id
    #                     morning_schedule = work_schedule.attendance_ids.filtered(
    #                         lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
    #                     )
    #                     if morning_schedule:
    #                         work_from = morning_schedule[0].hour_from
    #                         start_time = (datetime.min + timedelta(hours=work_from)).time()
    #                     else:
    #                         start_time = None  # No valid start time found
    #
    #             # Calculate late check-in if a valid start time is found
    #             if start_time and custom_check_in_time > start_time:
    #                 t1 = timedelta(hours=custom_check_in_time.hour, minutes=custom_check_in_time.minute)
    #                 t2 = timedelta(hours=start_time.hour, minutes=start_time.minute)
    #                 late_duration = t1 - t2
    #                 rec.late_check_in = int(late_duration.total_seconds() / 60)  # Late in minutes
    #             elif rec.emp_status == 'lieu':
    #                 rec.late_check_in = 0

    # @api.depends('custom_check_in')
    # def get_late_minutes(self):
    #     for rec in self:
    #         rec.late_check_in = 0.0
    #         if rec.custom_check_in:
    #             week_day = rec.sudo().check_in.weekday()
    #             print('week_day', week_day)
    #             if rec.employee_id.contract_id:
    #                 work_schedule = rec.sudo().employee_id.contract_id.resource_calendar_id
    #                 for schedule in work_schedule.sudo().attendance_ids:
    #                     if schedule.dayofweek == str(week_day) and schedule.day_period == 'morning':
    #                         work_from = schedule.hour_from
    #                         result = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                         print("result :", result)
    #                         user_tz = self.env.user.tz
    #                         dt = rec.custom_check_in
    #
    #                         if user_tz in pytz.all_timezones:
    #                             old_tz = pytz.timezone('UTC')
    #                             new_tz = pytz.timezone('Asia/Dhaka')  # Use Asia/Dhaka time zone
    #                             dt = pytz.UTC.localize(dt).astimezone(new_tz).replace(tzinfo=None)
    #                         str_time = dt.strftime("%H:%M")
    #                         check_in_date = datetime.strptime(str_time, "%H:%M").time()
    #                         start_date = datetime.strptime(result, "%H:%M").time()
    #                         t1 = timedelta(hours=check_in_date.hour, minutes=check_in_date.minute)
    #                         t2 = timedelta(hours=start_date.hour, minutes=start_date.minute)
    #                         if check_in_date > start_date:
    #                             final = t1 - t2
    #                             print("final", final)
    #                             rec.late_check_in = final.total_seconds() / 60
    ###pervious code
    # def update_filtered_ot_hours(self, company_id=None, date_from=None, date_to=None,ot_hour=None):
    #     domain = []
    #     # Add company filter
    #     if company_id:
    #         domain.append(('employee_id.company_id', '=', company_id))
    #     # Add date range filter
    #     if date_from:
    #         domain.append(('check_in', '>=', date_from))
    #     if date_to:
    #         domain.append(('check_in', '<=', date_to))
    #     # Search for the records that match the filters
    #     records = self.search(domain)
    #     if ot_hour and ot_hour > 0:
    #         records.write({'ot_hour': ot_hour})
    #         return records
    #     for record in records:
    #         # if ot_hour == 0:
    #         #     record.write({'ot_hour': 0})
    #         #     continue
    #         ot_hours = 0
    #         # Check if the record falls on a public or executive holiday
    #         public_holiday_ot = self._calculate_public_holiday_ot(record)
    #         if public_holiday_ot:
    #             ot_hours += public_holiday_ot
    #         else:
    #             check_out_day = record.check_out.weekday()
    #             contract = record.employee_id.contract_id
    #             if contract:
    #                 weekend_days = self._get_weekend_days(contract)
    #                 ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
    #                 if ot_hours:
    #                     record.ot_hour = ot_hours
    #             ot_hours = record.ot_hour
    #         # Apply the new logic
    #         if ot_hours < 1:
    #             ot_hours = 0
    #         else:
    #             # Round OT hours to the nearest 0.5 increment
    #             ot_hours = floor(ot_hours * 2) / 2
    #         # Update the record with the recalculated value
    #         record.write({'ot_hour': ot_hours})
    #     return records

    def update_filtered_ot_hours(self, company_id=None, date_from=None, date_to=None, ot_hour=None):
        domain = []
        # Add company filter
        if company_id:
            domain.append(('employee_id.company_id', '=', company_id))
        # Add date range filter
        if date_from:
            domain.append(('check_in', '>=', date_from))
        if date_to:
            domain.append(('check_in', '<=', date_to))

        # Search for the records that match the filters
        records = self.search(domain)

        # If ot_hour is provided from wizard, update directly
        if ot_hour is not None:
            records.write({'ot_hour': ot_hour})
            return records
        else:
            # Otherwise, recalculate OT based on existing logic
            for record in records:
                ot_hours = 0
                # Check if the record falls on a public or executive holiday
                public_holiday_ot = self._calculate_public_holiday_ot(record)
                if public_holiday_ot:
                    ot_hours += public_holiday_ot
                else:
                    check_out_day = record.check_out.weekday()
                    contract = record.employee_id.contract_id
                    if contract:
                        weekend_days = self._get_weekend_days(contract)
                        ot_hours = self._calculate_weekend_ot(record, check_out_day, weekend_days)
                        if ot_hours:
                            record.ot_hour = ot_hours
                    ot_hours = record.ot_hour

                # Apply the new logic
                if ot_hours < 1:
                    ot_hours = 0
                else:
                    # Round OT hours to the nearest 0.5 increment
                    from math import floor
                    ot_hours = floor(ot_hours * 2) / 2

                # Update the record with the recalculated value
                record.write({'ot_hour': ot_hours})
            return records

    def update_employee_ot_hours(self, employee_id, ot_hour, date_from, date_to):
        """
        Updates OT hours for a specific employee within a given date range.
        """
        attendances = self.search([
            ('employee_id', '=', employee_id),
            ('check_in', '>=', date_from),
            ('check_in', '<=', date_to)
        ])
        for attendance in attendances:
            ot_hours = ot_hour
            attendance.write({'ot_hour': ot_hours})
        return attendances

    # def write(self, vals):
    #     res = super().write(vals)
    #     if 'check_in' in vals or 'emp_status' in vals:
    #         self.get_late_minutes()  # আপনার মেথডের নাম
    #     return res
