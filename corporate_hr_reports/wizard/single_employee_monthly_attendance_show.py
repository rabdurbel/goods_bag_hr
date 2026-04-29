from odoo import fields, models, api
import xlwt
from datetime import datetime, timezone, timedelta, time
import base64
from io import BytesIO


class SingleEmployeeAttendanceShow(models.TransientModel):
    _name = "single.employee.attendance.show"
    _description = "by this we can see single employee date range wise attendance"

    employee = fields.Many2one("hr.employee", string="Employee", required=True)
    company = fields.Many2one('res.company', string="Company", required=True)
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    # def _get_ot_hour(self, attendance, custom_day_status):
    #     if custom_day_status:
    #         return 0
    #     return attendance.ot_hour or 0

    @api.onchange('company')
    def _onchange_company(self):
        """Update domain for employee field based on selected company."""
        if self.company:
            domain = [('company_id', '=', self.company.id)]
            return {'domain': {'employee': domain}}
        else:
            return {'domain': {'employee': []}}

    def get_shift_end_time(self, employee_id, date):
        """Fetches the shift end time for the given employee and date."""
        # Fetch the shift assignments for the employee within the date range
        shift_assignments = self.env['work.shift.assign'].search([
            ('employee_shift_id', '=', employee_id),
            ('date_from', '<=', date),
            ('date_to', '>=', date)
        ])
        # Default shift end time
        shift_end_time = ""
        # Determine the relevant shift end time
        for shift_assign in shift_assignments:
            if shift_assign.date_from <= date <= shift_assign.date_to:
                shift_end_time = shift_assign.shift_name.shift_end_time
                break
        return shift_end_time

    def _get_contract_shift_end_time(self, employee, attendance_date):
        """
        Get shift end time from employee's active contract working hours
        Returns time string in format "HH:MM:SS" or None if not found
        """
        # Find active contract on the attendance date
        contract = self.env['hr.contract'].search([
            ('employee_id', '=', employee.id),
            ('state', '=', 'open'),
            ('date_start', '<=', attendance_date),
            '|', ('date_end', '=', False), ('date_end', '>=', attendance_date)
        ], limit=1)

        if contract and contract.resource_calendar_id:
            # Get the maximum hour_to from all attendances (end time)
            attendances = contract.resource_calendar_id.attendance_ids
            if attendances:
                max_end_time = max(attendances.mapped('hour_to'))
                print(f"Contract found - Max end time (hour_to): {max_end_time}")  # Debug print

                # Convert float to time string
                hours = int(max_end_time)
                minutes = int((max_end_time - hours) * 60)
                seconds = int(((max_end_time - hours) * 60 - minutes) * 60)

                result = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                print(f"Returning shift end time: {result}")  # Debug print
                return result
            else:
                print("No attendances found in calendar")

        print("No contract or calendar found")
        return None

    # def parse_time(self, time_value):
    #     """Parses a time value (string or float) into a datetime.time object."""
    #     if isinstance(time_value, str):
    #         try:
    #             return datetime.strptime(time_value, "%H:%M").time()
    #         except ValueError:
    #             return time(15, 30)  # Default to 17:00 if parsing fails
    #     elif isinstance(time_value, (float, int)):
    #         # If time_value is a float or int, convert it to a string with the format "HH:MM"
    #         try:
    #             hours = int(time_value)
    #             minutes = int((time_value - hours) * 100)
    #             return time(hours, minutes)
    #         except (ValueError, TypeError):
    #             return time(15, 30)  # Default to 17:00 if conversion fails
    #     else:
    #         return time(15, 30)  # Default to 17:00 for other invalid types

    def parse_time(self, time_value):
        """Parses a time value (string or float) into a datetime.time object."""
        if isinstance(time_value, str):
            try:
                # Handle different time formats
                if ':' in time_value:
                    # Format like "14:30:00" or "14:30"
                    parts = time_value.split(':')
                    hours = int(parts[0])
                    minutes = int(parts[1])
                    return time(hours, minutes)
                else:
                    return datetime.strptime(time_value, "%H:%M").time()
            except ValueError:
                print(f"Failed to parse time string: {time_value}")
                return time(15, 30)  # Default to 15:30
        elif isinstance(time_value, (float, int)):
            # Convert float to time
            hours = int(time_value)
            minutes = int((time_value - hours) * 60)
            print(f"Parsing float time {time_value} to {hours}:{minutes}")
            return time(hours, minutes)
        else:
            print(f"Invalid time value type: {type(time_value)}")
            return time(15, 30)

    def single_employee_attendance_report_generate(self):


        # fetch data
        emp_id = self.employee.employee_id_serial
        emp_name = self.employee.name
        emp_designation = self.employee.job_title
        emp_join_date = self.employee.initial_employment_date or None
        gross_salary = self.employee.contract_id.wage
        # Calculate date range
        date_from = self.date_from
        date_to = self.date_to



        # Create a new workbook and sheet
        workbook = xlwt.Workbook()
        sheet = workbook.add_sheet("Attendance Report")
        # Define formatting for the merged cell
        company_format = xlwt.easyxf(
            'font:height 350,bold True;pattern: pattern solid, fore_colour gray25;align: horiz center; borders: top_color black, bottom_color black, right_color black, left_color black,left thin, right thin, top thin, bottom thin;'
        )
        format_address = xlwt.easyxf('font:height 200;align: horiz center;')
        format_address.alignment.vert = xlwt.Alignment.VERT_CENTER
        signature_format = xlwt.easyxf('font:height 200;align: horiz center; font:bold 1')
        signature_format.alignment.vert = xlwt.Alignment.VERT_BOTTOM
        header_format = xlwt.easyxf('font:height 200;align: horiz center; font:bold 1')
        data_format = xlwt.easyxf('font:height 200;align: horiz center;')

        # Add company name and address
        active_company = self.company
        company_name = active_company.name
        street = active_company.street
        street2 = active_company.street2
        city = active_company.city
        # state = active_company.state_id.name
        country = active_company.country_id.name
        # Build the company address
        company_address = f"{street}, {street2}, {city}, {country}"
        # Merge the cells for company name and address
        sheet.write_merge(0, 0, 0, 6, company_name, company_format)
        sheet.write_merge(1, 1, 0, 6, company_address, format_address)
        # Set the cell height for the merged cell
        company_row_height = 450
        address_row_height = 400
        sheet.row(0).height_mismatch = True
        sheet.row(0).height = company_row_height
        sheet.row(1).height_mismatch = True
        sheet.row(1).height = address_row_height

        # employee information add
        employee_info = f"ID No: {emp_id}      Name: {emp_name}             Designation: {emp_designation}\nJoin Date: {emp_join_date} "
        sheet.write_merge(2, 2, 0, 6, employee_info)
        employee_info_row_height = 600
        sheet.row(2).height_mismatch = True
        sheet.row(2).height = employee_info_row_height



        # Define the headers
        headers = ["Date", "Weekday", "In Time", "Out Time", "Late", "OT", "Status"]
        # Write the headers
        for col, header in enumerate(headers):
            sheet.write(3, col, header, header_format)
        # Write the attendance data
        row = 4
        delta = timedelta(days=1)
        date_range = []
        while date_from <= date_to:
            date_range.append(date_from)
            date_from += delta
        print("date ranges", date_range)
        absent_count = 0
        late_count = 0
        late_approved = 0
        holiday = 0
        present = 0
        total_ot = 0
        weekend_count = 0
        leave_count = 0
        for date in date_range:
            # from datetime import datetime, time
            #
            # day_start = datetime.combine(date, time.min)
            # day_end = datetime.combine(date, time.max)

            print("data", date)
            attendance = self.env['hr.attendance'].search([
                ('employee_id', '=', self.employee.id),
                ('check_in', '!=', False),
                ('check_in', '>=', date),
                ('check_in', '<=', date)
            ], limit=1)
            print("atten", attendance)
            # Check if casual leave was taken on this date
            casual_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Casual Leave'),  # Change to the actual code for CL
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            # Check if sick leave was taken on this date
            sick_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Sick Leave'),  # Change to the actual name for SL status
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            maternity_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Maternity Leave'),  # Change to the actual name for SL status
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            compensatory_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Lieu Leave'),  # Change to the actual name for SL status
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            lwp_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Leave Without Pay'),  # Change to the actual name for SL status
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            accident_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Accident Leave'),  # Change to the actual name for SL status
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            earn_leave = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('holiday_status_id.name', '=', 'Earn Leave'),  # Change to the actual name for SL status
                ('request_date_from', '<=', date),
                ('request_date_to', '>=', date),
                ('state', '=', 'validate'),
            ], limit=1)
            custom_day_status = self.env['custom.day.status'].search([
                ('company', '=', self.company.id),  # Filter by company
                ('date_from', '<=', date),
                ('date_to', '>=', date),
                ('day_status', '=', 'work_day')  # Only consider work_day status
            ], limit=1)
            # Determine the shift end time based on whether the employee has assigned shifts
            # Determine the shift end time
            custom_out_punch_time = self.get_custom_out_punch_time(self.company, date)
            if custom_out_punch_time:
                shift_end_time_str = f"{int(custom_out_punch_time)}:{int((custom_out_punch_time - int(custom_out_punch_time)) * 60)}"
                print(f"Using custom_out_punch_time: {shift_end_time_str}")
            else:
                if self.employee.employee_shift:
                    shift_end_time_str = self.get_shift_end_time(self.employee.id, date)
                    print(f"Using employee_shift: {shift_end_time_str}")
                else:
                    # First try to get shift end time from hr.contract
                    shift_end_time_str = self._get_contract_shift_end_time(self.employee, date)
                    print(f"Using contract shift end time: {shift_end_time_str}")

            shift_end_time = self.parse_time(shift_end_time_str)
            check_in_time_str = attendance.check_in.strftime("%H:%M") if attendance.check_in else ""
            check_out_time_str = attendance.check_out.strftime("%H:%M") if attendance.check_out else ""
            check_in_time = self.parse_time(check_in_time_str)
            check_out_time = self.parse_time(check_out_time_str)
            print("check_in_time ============", check_in_time)
            print("check_out_time ============", check_out_time)
            print("shift_end_time ============", shift_end_time)
            # Default OT
            # ===== FINAL OT LOGIC (work_day respected) =====
            ot_hour = 0

            if attendance and attendance.check_in:
                if not custom_day_status:
                    ot_hour = attendance.ot_hour or 0

            if ot_hour:
                total_ot += ot_hour
            # ot_hour = attendance.ot_hour
            # if ot_hour:
            #     total_ot += ot_hour
            # if attendance.check_in:
            #     present += 1
            # else:
            #     absent_count += 1
            day_of_week = date.strftime("%A")
            status = 'A'
            # Updated weekend checking logic
            weekend_days = {
                'Monday': self.employee.contract_id.monday,
                'Tuesday': self.employee.contract_id.tuesday,
                'Wednesday': self.employee.contract_id.wednesday,
                'Thursday': self.employee.contract_id.thursday,
                'Friday': self.employee.contract_id.friday,
                'Saturday': self.employee.contract_id.saturday,
                'Sunday': self.employee.contract_id.sunday
            }
            # is_working_holiday = (day_of_week == "Saturday" and self.employee.contract_id.saturday) or (day_of_week == "Friday" and self.employee.contract_id.friday)
            is_working_holiday = weekend_days.get(day_of_week, False)
            # Check if the date is within the custom.day.status date range and marked as a work day
            # custom_day_status = self.env['custom.day.status'].search([
            #     ('company', '=', self.company.id),  # Filter by company
            #     ('date_from', '<=', date),
            #     ('date_to', '>=', date),
            #     ('day_status', '=', 'work_day')  # Only consider work_day status
            # ], limit=1)

            if custom_day_status:
                # If the day is marked as a work day in custom.day.status, treat it as a work day
                if attendance.check_in:
                    status = "P"  # Present
                    present += 1
                else:
                    status = "A"  # Absent
                    absent_count += 1
            else:
                if self.is_executive_leave(date):
                    status = 'EOL'
                    holiday += 1
                elif self.employee.employee_weekend_eligible:
                    if self.is_special_weekend(date, day_of_week):
                        status = 'WH'
                        weekend_count += 1
                elif not self.employee.employee_weekend_eligible and is_working_holiday:
                    status = "WH"
                    weekend_count += 1
                elif self.is_global_leave(date):
                    status = "FH"
                    holiday += 1
                elif casual_leave:
                    status = "CL"  # Set status as "CL" if casual leave is taken
                    leave_count += 1
                elif sick_leave:
                    status = "ML"
                    leave_count += 1
                elif earn_leave:
                    status = "EL"
                    leave_count += 1
                elif maternity_leave:
                    status = "MTL"
                    leave_count += 1
                elif compensatory_leave:
                    status = "LIEU"
                    leave_count += 1
                elif lwp_leave:
                    status = "LWP"
                    leave_count += 1
                elif accident_leave:
                    status = "ACL"
                    leave_count += 1
                elif attendance and attendance.check_in and attendance.check_out and (
                # elif attendance.check_in and attendance.check_out and (
                        check_in_time == check_out_time or check_out_time < shift_end_time):
                    status = "A"  # Mark as absent if check-in and check-out times are the same or check-out is before 17:00
                    absent_count += 1
                elif attendance.emp_status == 'absent':
                    status = "A"
                    absent_count += 1
                elif attendance.check_in and not attendance.late_check_in:
                    status = "P"  # Set status as "P" if the employee is present
                    present += 1
                elif attendance.check_in and attendance.late_approve:
                    status = "LA"
                    late_approved += 1
                    present += 1
                elif attendance.late_check_in:
                    status = "LP"
                    present += 1

                else:
                    status = "A"  # Set status as "A" if the employee is absent
                    absent_count += 1
            date_str = date.strftime("%d-%m-%Y")
            weekday = date.strftime("%A")
            check_in_time = ""
            if attendance.check_in:
                check_in_time = attendance.check_in.strftime("%H:%M")
            check_out_time = ""
            if attendance.check_out:
                check_out_time = attendance.check_out.strftime("%H:%M")
            late_minutes = attendance.late_check_in
            if late_minutes and not is_working_holiday:
                late_count += 1

            # Write the data to the respective columns
            sheet.write(row, 0, date_str, data_format)
            sheet.write(row, 1, weekday, data_format)
            sheet.write(row, 2, check_in_time, data_format)
            sheet.write(row, 3, check_out_time, data_format)
            sheet.write(row, 4, late_minutes, data_format)
            sheet.write(row, 5, ot_hour, data_format)
            sheet.write(row, 6, status, data_format)
            row += 1

        # here at the last or bottom of page we design
        total_days = len(date_range)
        total_late = late_count - late_approved
        present_deduct_by_late = int(total_late / 3)
        if absent_count < 0:
            absent_count = 0
        payable_days = present + leave_count + holiday + weekend_count - absent_count
        payable_days = payable_days - present_deduct_by_late
        if payable_days > total_days:
            payable_days = total_days
        text = f"Total: {total_days}     Payable: {payable_days}      Absent: {absent_count}    OT :{total_ot}   Leave: {leave_count}      Late: {total_late}     Holiday: {holiday}       Week-End: {weekend_count}"
        # sheet.write_merge(row + 2, row + 2, 0, 6, text, format_address)
        # signature = f"Prepared By                     Checked By                      Approved By  "
        # sheet.write_merge(row + 3, row + 6, 0, 6, signature, signature_format)
        # Save the workbook
        output = BytesIO()
        workbook.save(output)
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'employee_monthly_attendance_report.xls'
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'single.employee.attendance.show',
            'target': 'new',
            'res_id': self.id
        }

    def get_custom_out_punch_time(self, company, date):
        """Fetch custom out punch time for the given employee and date."""
        custom_time = self.env['custom.out.punch.time'].search([
            ('company', '=', company.id),
            ('date_from', '<=', date),
            ('date_to', '>=', date),
        ], limit=1)
        if custom_time:
            return custom_time.out_punch_time
        return None

    def is_special_weekend(self, date, day_of_week):
        """
        Check if the given date falls within any special weekend period
        and if the day of the week is considered a weekend.
        """
        special_weekends = self.employee.employee_weekend_ids.filtered(
            lambda d: d.date_from <= date <= d.date_to
        )
        if special_weekends:
            # Check if the current day of the week is a weekend day for any special weekend record
            return any(
                getattr(special_weekend, day_of_week.lower(), False)
                for special_weekend in special_weekends
            )
        # If the date does not match any special weekend period, get the last special weekend record
        last_special_weekend = self.employee.employee_weekend_ids.filtered(
            lambda d: d.date_to < date
        ).sorted(key=lambda d: d.date_to, reverse=True)
        if last_special_weekend:
            # Apply the weekday settings from the last special weekend record
            return getattr(last_special_weekend[0], day_of_week.lower(), False)
        return False

    def count_weekend(self, date_from, date_to):
        count = 0
        current_date = date_from
        weekend_days = {
            'Monday': self.employee.contract_id.monday,
            'Tuesday': self.employee.contract_id.tuesday,
            'Wednesday': self.employee.contract_id.wednesday,
            'Thursday': self.employee.contract_id.thursday,
            'Friday': self.employee.contract_id.friday,
            'Saturday': self.employee.contract_id.saturday,
            'Sunday': self.employee.contract_id.sunday
        }
        while current_date <= date_to:
            if self.employee.end_date_of_contract and current_date >= self.employee.end_date_of_contract:
                break
            day_of_week = current_date.strftime("%A")
            is_working_holiday = weekend_days.get(day_of_week, False)
            # if weekend_days.get(day_of_week, False):
            #     count += 1
            if self.employee.employee_weekend_eligible:
                if self.is_special_weekend(current_date, day_of_week):
                    count += 1
            elif not self.employee.employee_weekend_eligible and is_working_holiday:
                # Count standard weekends if not eligible for special weekends
                count += 1
            current_date += timedelta(days=1)
        return count

    def get_leave_count(self, employee_id, date_from, date_to):
        leave_count = self.env['hr.leave'].search_count([
            ('employee_id', '=', employee_id),
            ('request_date_from', '<=', date_to),
            ('request_date_to', '>=', date_from)
        ])
        print("leave count", leave_count)
        return leave_count

    def get_global_leave_count(self, calendar_id, date_from, date_to):
        calendar = self.env['resource.calendar'].browse(calendar_id)
        date_from_datetime = datetime.combine(date_from, datetime.min.time())
        date_to_datetime = datetime.combine(date_to, datetime.min.time())
        holiday_count = calendar.global_leave_ids.filtered(
            lambda leave: leave.date_from <= date_to_datetime and leave.date_to >= date_from_datetime
        )
        print("holiday_count", holiday_count)
        return len(holiday_count)

    def is_global_leave(self, date):
        if self.employee.end_date_of_contract and date >= self.employee.end_date_of_contract:
            return False
        work_location_company = self.employee.work_location_company
        # If no work location is set, default to self.company.id
        if not work_location_company:
            work_location_company = self.company
        return bool(self.env['resource.calendar.leaves'].search([
            ('date_from', '<=', date),
            ('date_to', '>=', date),
            ('resource_id', '=', False),
            ('leave_type', '=', 'public'),
            ('company_id', '=', work_location_company.id)
        ], limit=1))

    def is_executive_leave(self, date):
        if self.employee.end_date_of_contract and date >= self.employee.end_date_of_contract:
            return False
        work_location_company = self.employee.work_location_company
        # If no work location is set, default to self.company.id
        if not work_location_company:
            work_location_company = self.company
        return bool(self.env['resource.calendar.leaves'].search([
            ('date_from', '<=', date),
            ('date_to', '>=', date),
            ('resource_id', '=', False),
            ('leave_type', '=', 'executive'),
            ('company_id', '=', work_location_company.id)
        ], limit=1))



