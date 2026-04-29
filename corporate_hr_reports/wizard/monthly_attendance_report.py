import math

from addons.hr_contract.models.hr_contract import Contract
from odoo import api, fields, models, _
import xlwt
from datetime import datetime, timezone, timedelta, date, time
import base64
from io import BytesIO
from collections import defaultdict
from odoo.fields import Date


class MonthlyAllEmployeeAttendanceShow(models.TransientModel):
    _name = 'monthly.employee.attendance.wizard'

    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    company = fields.Many2one('res.company', string="Company", required=True)
    department = fields.Many2one('hr.department', string="Department")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def calculate_total_days(self, date_from, date_to):
        # Calculate the total days in the date range (inclusive of both dates)
        total_days = (date_to - date_from).days + 1
        return total_days

    def get_shift_end_time(self, employee_id, date):
        """Fetches the shift end time for the given employee and date."""
        # Fetch the shift assignments for the employee within the date range
        if isinstance(date, str):
            try:
                # Assuming the date string format is 'dd-mm-yy', adjust if different
                date = datetime.strptime(date, "%d-%m-%y").date()
            except ValueError:
                raise ValueError("Unsupported date format: {}".format(date))
        elif isinstance(date, datetime):
            date = date.date()
        shift_assignments = self.env['work.shift.assign'].search([
            ('employee_shift_id', '=', employee_id),
            ('date_from', '<=', date),
            ('date_to', '>=', date)
        ])
        # Default shift end time
        shift_end_time = ""
        # Determine the relevant shift end time
        for shift_assign in shift_assignments:
            date_from = shift_assign.date_from.date() if isinstance(shift_assign.date_from,
                                                                    datetime) else shift_assign.date_from
            date_to = shift_assign.date_to.date() if isinstance(shift_assign.date_to,
                                                                datetime) else shift_assign.date_to
            print("data arj", date_from, date_to, date)
            if date_from <= date <= date_to:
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
            max_end_time = max(contract.resource_calendar_id.attendance_ids.mapped('hour_to'))

            # Convert float to time string
            hours = int(max_end_time)
            minutes = int((max_end_time - hours) * 60)

            return f"{hours:02d}:{minutes:02d}:00"

        return None


    def parse_time(self, time_value):
        """Parses a time value (string or float) into a datetime.time object."""
        if isinstance(time_value, str):
            try:
                return datetime.strptime(time_value, "%H:%M").time()
            except ValueError:
                return time(15, 30)  # Default to 17:00 if parsing fails
        elif isinstance(time_value, (float, int)):
            # If time_value is a float or int, convert it to a string with the format "HH:MM"
            try:
                hours = int(time_value)
                minutes = int((time_value - hours) * 100)
                return time(hours, minutes)
            except (ValueError, TypeError):
                return time(15, 30)  # Default to 17:00 if conversion fails
        else:
            return time(15, 30)  # Default to 17:00 for other invalid types



    def monthly_all_employee_attendance_generate(self):
        # Get all employee data from hr.employee model
        total_days = self.calculate_total_days(self.date_from, self.date_to)
        employee_domain = [
            ('company_id', '=', self.company.id), ('contract_ids.state', '=', 'open'),
        ]
        if self.department:
            employee_domain.append(('department_id', '=', self.department.id))
        employees = self.env['hr.employee'].sudo().search(employee_domain)
        all_employee_attendance_details = []

        # Create a dictionary to store attendance status for all employees
        employees_attendance = {}
        for employee in employees:
            employee_id = employee.employee_id_serial
            name = employee.name
            designation = employee.job_title
            department = employee.department_id.name
            join_date = employee.initial_employment_date
            employees_attendance[employee_id] = {
                'employeeId': employee_id,
                'name': name,
                'designation': designation,
                'department': department,
                'join_date': join_date,
                'check_in': {},
                'check_out': {},
                'late': 0,
            }

        domain = [
            ('check_in', '>=', self.date_from),
            ('check_in', '<=', self.date_to),
            ('employee_id.company_id', '=', self.company.id)
        ]
        if self.department:
            domain.append(('employee_id.department_id', '=', self.department.id))
        atten = self.env['hr.attendance'].sudo().search(domain)

        # Only consider departments that belong to the selected company
        department_domain = [('company_id', '=', self.company.id)]
        departments = self.env['hr.department'].sudo().search(department_domain)

        leave_domain = [
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to)
        ]
        if self.department:
            leave_domain.append(('employee_id.department_id', '=', self.department.id))
        leave_records = self.env['hr.leave'].sudo().search(leave_domain)

        for rec in atten:
            employee_id = rec.employee_id.employee_id_serial
            check_in_localized = rec.check_in
            check_out_localized = rec.check_out
            check_in_datetime = check_in_localized.strftime('%H:%M:%S')
            check_out_datetime = check_out_localized.strftime('%H:%M:%S') if check_out_localized else None
            check_in_date = check_in_localized.strftime('%d-%m-%y')
            late = rec.late_check_in
            late_approved = rec.late_approve
            late_adjusted = rec.late_adjusted
            status = rec.emp_status

            if employee_id in employees_attendance:
                if check_in_date not in employees_attendance[employee_id]['check_in']:
                    employees_attendance[employee_id]['check_in'][check_in_date] = {
                        'check_in_datetime': [check_in_datetime], 'status': status}
                else:
                    employees_attendance[employee_id]['check_in'][check_in_date]['check_in_datetime'].append(
                        check_in_datetime)

                # Handle check_out times
                if check_in_date not in employees_attendance[employee_id]['check_out']:
                    employees_attendance[employee_id]['check_out'][check_in_date] = [check_out_datetime]
                else:
                    employees_attendance[employee_id]['check_out'][check_in_date].append(check_out_datetime)

                if not (late_approved or late_adjusted):
                    employees_attendance[employee_id]['late'] += 1 if late else 0

        # Process leave records
        for leave in leave_records:
            if leave.state == 'validate':
                employee_id = leave.employee_id.employee_id_serial
                leave_type = leave.holiday_status_id.name
                leave_quantity = leave.leave_hours

                if employee_id in employees_attendance:
                    if 'leaves' not in employees_attendance[employee_id]:
                        employees_attendance[employee_id]['leaves'] = {
                            'casual_leave': 0,
                            'sick_leave': 0,
                            'lwp': 0,
                            'lieu_leave': 0,
                            'special_leave': 0,
                            'short_leave': 0,
                            'total_leave': 0,
                        }

                    if leave_type == 'Casual Leave':
                        employees_attendance[employee_id]['leaves']['casual_leave'] += leave_quantity
                    elif leave_type == 'Sick Leave':
                        employees_attendance[employee_id]['leaves']['sick_leave'] += leave_quantity
                    elif leave_type == 'Leave Without Pay':
                        employees_attendance[employee_id]['leaves']['lwp'] += leave_quantity
                    elif leave_type == 'Lieu Leave':
                        employees_attendance[employee_id]['leaves']['lieu_leave'] += leave_quantity
                    elif leave_type == 'Special Leave':
                        employees_attendance[employee_id]['leaves']['special_leave'] += leave_quantity
                    elif leave_type == 'Short Leave':
                        employees_attendance[employee_id]['leaves']['short_leave'] += leave_quantity

                    employees_attendance[employee_id]['leaves']['total_leave'] += leave_quantity
                else:
                    print(f"Employee {employee_id} not found in attendance data.")

        # Sort employees by department and designation priority
        result = sorted(list(employees_attendance.values()), key=lambda x: (
            self.get_department_priority(x['department'], departments),
            self.get_job_designation_priority(x['designation'], x['department'])
        ))

        workbook = xlwt.Workbook(encoding='utf-8')
        worksheet = workbook.add_sheet('Monthly All Employee Attendance Report')

        date_range_list = [self.date_from + timedelta(days=i) for i in range((self.date_to - self.date_from).days + 1)]
        attendance_dates = [date.strftime('%d-%m-%y') for date in date_range_list]

        # Add report title, address and date range
        title_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
        department_style = xlwt.easyxf('font: bold on; align: vert center, horiz left')
        num_columns = 5 + len(attendance_dates) + 9 - 1

        # Add company name and address
        active_company = self.company
        company_name = active_company.name
        street = active_company.street
        street2 = active_company.street2
        city = active_company.city
        country = active_company.country_id.name
        company_address = f"{street}, {street2}, {city}, {country}"

        worksheet.write_merge(0, 0, 0, num_columns, company_name, title_style)
        worksheet.write_merge(1, 1, 0, num_columns, company_address, title_style)
        month_name = self.date_to.strftime('%B %Y')
        date_range = f"{self.date_from.strftime('%d-%m-%Y')} to {self.date_to.strftime('%d-%m-%Y')} \t ({month_name}) \n Monthly Attendance Report "
        worksheet.write_merge(2, 2, 0, num_columns, date_range, title_style)

        date_range_row_height = 600
        worksheet.row(2).height_mismatch = True
        worksheet.row(2).height = date_range_row_height

        header_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center;')
        header_style.font.height = 0x090
        centered_style = xlwt.easyxf('align:vertical center, horizontal center;')
        worksheet.col(2).width = 5000

        designation_style = xlwt.easyxf('align:vertical center, horizontal center;')
        designation_style.alignment.wrap = 1
        worksheet.col(1).width = 5000

        name_style = xlwt.easyxf('align:vertical center, horizontal center;')
        name_style.alignment.wrap = 1

        # Set column widths
        worksheet.col(3 + len(attendance_dates)).width = 800  # late days
        worksheet.col(4 + len(attendance_dates)).width = 950  # WH
        worksheet.col(5 + len(attendance_dates)).width = 900  # FH
        worksheet.col(6 + len(attendance_dates)).width = 900  # CL
        worksheet.col(7 + len(attendance_dates)).width = 900  # SL
        worksheet.col(8 + len(attendance_dates)).width = 900  # LWP
        worksheet.col(9 + len(attendance_dates)).width = 900  # lieu
        worksheet.col(10 + len(attendance_dates)).width = 900  # SPL
        worksheet.col(11 + len(attendance_dates)).width = 900  # EL
        worksheet.col(12 + len(attendance_dates)).width = 900  # total leave
        worksheet.col(13 + len(attendance_dates)).width = 900  # absent
        worksheet.col(14 + len(attendance_dates)).width = 900  # twd
        worksheet.col(15 + len(attendance_dates)).width = 900  # payable days
        worksheet.col(16 + len(attendance_dates)).width = 900  # OT

        late_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on; ')
        late_format.font.height = 0x090
        leave_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on;')
        leave_format.font.height = 0x090

        # Adjust row numbers for headers and data
        header_row = 3
        data_start_row = 4

        worksheet.write(header_row, 0, 'ID', header_style)
        worksheet.write(header_row, 1, 'Name', header_style)
        worksheet.write(header_row, 2, 'Designation', header_style)

        num_leave_columns = 3
        num_columns += num_leave_columns

        worksheet.write(header_row, 3 + len(attendance_dates), 'Late Days', late_format)
        row_height = 1100
        worksheet.row(header_row).height_mismatch = True
        worksheet.row(header_row).height = row_height

        worksheet.write(header_row, 4 + len(attendance_dates), 'WH', header_style)
        worksheet.write(header_row, 5 + len(attendance_dates), 'FH', header_style)
        worksheet.write(header_row, 6 + len(attendance_dates), 'CL(Hour)', leave_format)
        worksheet.write(header_row, 7 + len(attendance_dates), 'ML(Hour)', leave_format)
        worksheet.write(header_row, 8 + len(attendance_dates), 'LWP(Hour)', leave_format)
        worksheet.write(header_row, 9 + len(attendance_dates), 'Lieu', leave_format)
        worksheet.write(header_row, 10 + len(attendance_dates), 'SPL', leave_format)
        worksheet.write(header_row, 11 + len(attendance_dates), 'EL', leave_format)
        worksheet.write(header_row, 12 + len(attendance_dates), 'Total Leave(D)', leave_format)
        worksheet.write(header_row, 13 + len(attendance_dates), 'Absent', leave_format)
        worksheet.write(header_row, 14 + len(attendance_dates), 'TWD', leave_format)
        worksheet.write(header_row, 15 + len(attendance_dates), 'Payable Days', leave_format)
        worksheet.write(header_row, 16 + len(attendance_dates), 'OT', leave_format)

        # Set fixed width for date columns
        fixed_column_width = 1000
        for i in range(3, 3 + len(attendance_dates)):
            worksheet.col(i).width = fixed_column_width

        for i, attendance_date in enumerate(attendance_dates):
            day_of_month = date_range_list[i].day
            worksheet.write(header_row, i + 3, day_of_month, header_style)

        row = data_start_row

        # Department mapping
        department_mapping = {}
        for department in departments:
            department_mapping[department.name] = department

        department_groups = {}
        for employee_attendance in result:
            department = employee_attendance['department']
            if department not in department_groups:
                department_groups[department] = []
            department_groups[department].append(employee_attendance)



        # Helper functions
        def time_diff_in_hours(start_time_str, end_time_str):
            """Calculate difference between two times in hours"""
            try:
                if not start_time_str or not end_time_str:
                    return 0

                # Parse time strings
                start_time = datetime.strptime(start_time_str, "%H:%M:%S")
                end_time = datetime.strptime(end_time_str, "%H:%M:%S")

                # Calculate difference
                time_diff = end_time - start_time
                hours_diff = time_diff.total_seconds() / 3600

                # Handle overnight shifts (if end time is earlier than start time)
                if hours_diff < 0:
                    hours_diff += 24

                return hours_diff
            except Exception as e:
                print(f"Error calculating time difference: {e}")
                return 0

        def format_time(time_str):
            """Ensure time string is in HH:MM:SS format"""
            if not time_str:
                return "00:00:00"

            try:
                time_str = str(time_str).strip()

                # Handle different time formats
                if ':' in time_str:
                    parts = time_str.split(':')
                    if len(parts) == 2:  # HH:MM format
                        hours = parts[0].zfill(2)
                        minutes = parts[1].zfill(2)
                        return f"{hours}:{minutes}:00"
                    elif len(parts) == 3:  # HH:MM:SS format
                        hours = parts[0].zfill(2)
                        minutes = parts[1].zfill(2)
                        seconds = parts[2].zfill(2) if len(parts[2]) > 0 else "00"
                        return f"{hours}:{minutes}:{seconds}"
                else:
                    # Try to parse as float (e.g., 17.5)
                    try:
                        time_float = float(time_str)
                        hours = int(time_float)
                        minutes = int((time_float - hours) * 60)
                        return f"{hours:02d}:{minutes:02d}:00"
                    except:
                        pass

                return "00:00:00"
            except Exception as e:
                print(f"Error formatting time: {e}")
                return "00:00:00"

        for department, employees in department_groups.items():
            department_record = department_mapping.get(department)
            if department_record:
                department_priority = department_record.department_priority
            else:
                department_priority = float('inf')

            worksheet.write_merge(row, row, 0, num_columns - 1, department, department_style)
            row += 1

            # Sort employees by designation priority
            employees = sorted(employees, key=lambda x: (
                department_priority if department_priority != float('inf') else x['department'],
                self.get_job_designation_priority(x['designation'], x['department'])
            ))

            for employee_attendance in employees:
                # Initialize counters for this employee
                total_absent = 0
                total_working_day = 0
                total_public_holiday = 0
                total_lieu = 0

                employee_id = employee_attendance['employeeId']
                employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)

                # Get employee working hours per day
                if active_company.id == 35 :
                    hours_per_day = 6
                else:
                    hours_per_day = 9
                if employee and employee.contract_id and employee.contract_id.resource_calendar_id:
                    hours_per_day = employee.contract_id.resource_calendar_id.hours_per_day

                name = employee_attendance['name']
                designation = employee_attendance['designation']
                department = employee_attendance['department']
                attendance_records = employee_attendance['check_in']
                attendance_records_check_out = employee_attendance['check_out']

                late_days = employee_attendance.get('late', 0)
                deduct_weekend = self.count_deductible_weekends(employee_id, self.date_from, self.date_to)
                weekend = self.count_weekends(employee_id, self.date_from, self.date_to)
                weekend_total = weekend - deduct_weekend
                if weekend_total < 0:
                    weekend_total = 0

                    # মাসের মোট লিভ ঘণ্টা calculate করুন (প্রতিদিনের লুপের বাইরে)
                total_cl_monthly = self.casual_leave_count(employee_id)
                total_sl_monthly = self.sick_leave_count(employee_id)
                total_lwp_monthly = self.lwp_leave_count(employee_id)
                total_spl_monthly = self.special_leave_count(employee_id)
                total_earn_monthly = self.earn_leave_count(employee_id)

                # Calculate short leave and lieu leave monthly totals
                total_short_leave_monthly = 0
                total_lieu_monthly = 0

                worksheet.write(row, 0, employee_id, centered_style)
                worksheet.write(row, 1, name, name_style)

                # Adjust row height based on name length
                text_length = len(name)
                row_height = 300 * (text_length // 30)
                worksheet.row(row).height_mismatch = True
                worksheet.row(row).height = max(row_height, 400)

                worksheet.write(row, 2, designation, designation_style)

                # Adjust row height based on designation length
                if not designation:
                    text_length = 6
                else:
                    text_length = len(designation)
                row_height = 300 * (text_length // 30)
                worksheet.row(row).height_mismatch = True
                worksheet.row(row).height = max(row_height, 400)

                attendance_daywise_status = []
                for i, report_attendance_date in enumerate(attendance_dates):
                    col = i + 3
                    day_status = ""
                    # Ensure the date is in the correct format
                    if isinstance(report_attendance_date, str):
                        attendance_date = datetime.strptime(report_attendance_date, '%d-%m-%y').date()

                    # Check if the date is within the custom.day.status date range and marked as a work day
                    custom_day_status = self.env['custom.day.status'].search([
                        ('company', '=', self.company.id),
                        ('date_from', '<=', attendance_date),
                        ('date_to', '>=', attendance_date),
                        ('day_status', '=', 'work_day')
                    ], limit=1)

                    # Helper functions - এগুলো ফাংশনের শুরুতে যোগ করুন
                    def time_diff_in_hours(start_time, end_time):
                        """Calculate the difference between two times in hours."""
                        try:
                            start_time = datetime.strptime(start_time, "%H:%M:%S").time()
                            end_time = datetime.strptime(end_time, "%H:%M:%S").time()
                            start_seconds = start_time.hour * 3600 + start_time.minute * 60 + start_time.second
                            end_seconds = end_time.hour * 3600 + end_time.minute * 60 + end_time.second
                            diff_seconds = end_seconds - start_seconds
                            if diff_seconds < 0:  # Handle overnight shifts
                                diff_seconds += 24 * 3600
                            return diff_seconds / 3600
                        except:
                            return 0

                    def format_time(time_str):
                        """Ensure time string is in HH:MM:SS format"""
                        if time_str:
                            return time_str.zfill(8)  # Pad with leading zeros if needed
                        return "00:00:00"



                    # Custom work day এর জন্য shift end time বের করুন
                    shift_end_time = "0"  # Default fallback
                    if employee.employee_shift:
                        shift_end_time = self.get_shift_end_time(employee.id, report_attendance_date)
                        shift_end_time = str(shift_end_time)
                        shift_end_time = format_time(shift_end_time)
                    else:
                        # Fetch custom out punch time based on company and date range
                        custom_out_punch = self.env['custom.out.punch.time'].search([
                            ('company', '=', self.company.id),  # Filter by company
                            ('date_from', '<=', attendance_date),
                            ('date_to', '>=', attendance_date)
                        ], limit=1, order="date_from DESC")  # Get the latest entry

                        if custom_out_punch:
                            # Convert the float value to a time string (e.g., 17.5 -> "17:30")
                            out_punch_time_float = custom_out_punch.out_punch_time
                            hours = int(out_punch_time_float)
                            minutes = int((out_punch_time_float - hours) * 60)
                            shift_end_time = f"{hours:02d}:{minutes:02d}:00"
                        else:
                            # First try to get shift end time from hr.contract
                            shift_end_time = self._get_contract_shift_end_time(employee, attendance_date)
                            # shift_end_time = "17:00:00"  # Default fallback

                    shift_end_time = format_time(shift_end_time)

                    # Custom work day এর জন্য লজিক
                    if custom_day_status:
                        # Custom work day তে প্রথমে লিভ চেক করুন
                        casual_leave_hours = self.is_casual_leave(report_attendance_date, employee_id)
                        if casual_leave_hours > 0:
                            worksheet.write(row, col, 'CL', centered_style)
                            day_status = "CL"
                            # আংশিক লিভ হলে কাজের দিন হিসেবে গণ্য
                            if casual_leave_hours < hours_per_day:
                                total_working_day += 1

                        elif self.is_earn_leave(report_attendance_date, employee_id) > 0:
                            earn_hours = self.is_earn_leave(report_attendance_date, employee_id)
                            worksheet.write(row, col, 'EL', centered_style)
                            day_status = "EL"
                            if earn_hours < hours_per_day:
                                total_working_day += 1

                        elif self.is_lieu_leave(report_attendance_date, employee_id):
                            lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
                            if lieu_leave_type == 'half':
                                worksheet.write(row, col, 'LL(H)', centered_style)
                                day_status = "LL(H)"
                                total_working_day += 1
                                total_lieu_monthly += 0.5  # অর্ধেক দিন lieu leave যোগ করুন
                            elif lieu_leave_type == 'full':
                                worksheet.write(row, col, 'LL', centered_style)
                                day_status = "LL"
                                total_lieu_monthly += 1  # পূর্ণ দিন lieu leave যোগ করুন

                        # elif self.is_lieu_leave(report_attendance_date, employee_id):
                        #     lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
                        #     if lieu_leave_type == 'half':
                        #         worksheet.write(row, col, 'LL(H)', centered_style)
                        #         day_status = "LL(H)"
                        #         total_working_day += 1
                        #     elif lieu_leave_type == 'full':
                        #         worksheet.write(row, col, 'LL', centered_style)
                        #         day_status = "LL"
                        #         # পূর্ণ লিভ - শুধুমাত্র total_lieu_monthly তে যোগ হবে

                        elif self.is_sick_leave(report_attendance_date, employee_id) > 0:
                            sick_hours = self.is_sick_leave(report_attendance_date, employee_id)
                            worksheet.write(row, col, 'ML', centered_style)
                            day_status = "ML"
                            if sick_hours < hours_per_day:
                                total_working_day += 1

                        elif self.is_lwp_leave(report_attendance_date, employee_id) > 0:
                            lwp_hours = self.is_lwp_leave(report_attendance_date, employee_id)
                            worksheet.write(row, col, 'LWP', centered_style)
                            day_status = "LWP"
                            if lwp_hours < hours_per_day:
                                total_working_day += 1

                        elif self.is_short_leave(report_attendance_date, employee_id) > 0:
                            short_leave_hours = self.is_short_leave(report_attendance_date, employee_id)
                            worksheet.write(row, col, 'SL', centered_style)
                            day_status = "SL"
                            if short_leave_hours < hours_per_day:
                                total_working_day += 1

                        elif self.is_special_leave(report_attendance_date, employee_id) > 0:
                            spl_hours = self.is_special_leave(report_attendance_date, employee_id)
                            worksheet.write(row, col, 'SPL', centered_style)
                            day_status = "SPL"
                            if spl_hours < hours_per_day:
                                total_working_day += 1

                        # Custom work day তে লিভ না থাকলে attendance চেক করুন
                        elif report_attendance_date in attendance_records:
                            status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status',
                                                                                                         False)
                            atten_status = employee_attendance['check_in'].get(report_attendance_date, {}).get(
                                'emp_status', False)
                            attendance_record = attendance_records.get(report_attendance_date, {})
                            check_in_times = attendance_record.get('check_in_datetime', [])
                            check_out_times = [time for time in
                                               attendance_records_check_out.get(report_attendance_date, []) if
                                               time is not None]
                            check_in_time = min(check_in_times) if check_in_times else None
                            check_out_time = max(check_out_times) if check_out_times else None

                            if atten_status == 'absent':
                                worksheet.write(row, col, "A", centered_style)
                                day_status = "A"
                                total_absent += 1
                            elif status == 'travel':
                                worksheet.write(row, col, 'T', centered_style)
                                day_status = "T"
                                total_working_day += 1
                            elif check_in_time and check_out_time:
                                check_in_time = format_time(check_in_time)
                                check_out_time = format_time(check_out_time)

                                duration_hours = time_diff_in_hours(check_in_time, check_out_time)
                                if duration_hours < 2 or check_out_time < shift_end_time:
                                    worksheet.write(row, col, "A", centered_style)
                                    day_status = "A"
                                    total_absent += 1
                                else:
                                    worksheet.write(row, col, 'P', centered_style)
                                    day_status = "P"
                                    total_working_day += 1
                        else:
                            # Custom work day তে attendance নেই, লিভ নেই - তাই absent
                            worksheet.write(row, col, 'A', centered_style)
                            day_status = "A"
                            total_absent += 1

                    # If not a custom work day, use your existing logic
                    else:
                        # ... আপনার পুরানো লজিক এখানে রাখুন (line 437 থেকে 554 পর্যন্ত)
                        # শুধুমাত্র এই else ব্লকের ভিতরে আপনার পুরানো কোড রাখুন

                        if self.is_executive_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'EOL', centered_style)
                            total_public_holiday += 1
                            day_status = "EOL"
                        elif self.is_global_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'FH', centered_style)
                            total_public_holiday += 1
                            day_status = "FH"
                        elif self.is_casual_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'CL', centered_style)
                            cl_hour = self.is_casual_leave(report_attendance_date, employee_id)
                            day_status = "CL"
                            if cl_hour < hours_per_day:
                                total_working_day += 1
                        elif self.is_lieu_leave(report_attendance_date, employee_id):
                            lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
                            if lieu_leave_type == 'half':
                                worksheet.write(row, col, 'LL(H)', centered_style)
                                day_status = "LL(H)"
                                total_working_day += 1
                            elif lieu_leave_type == 'full':
                                worksheet.write(row, col, 'LL', centered_style)
                                day_status = "LL"
                                total_working_day += 1
                        elif self.is_sick_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'ML', centered_style)
                            sl_hour = self.is_sick_leave(report_attendance_date, employee_id)
                            day_status = "ML"
                            if sl_hour < hours_per_day:
                                total_working_day += 1
                        elif self.is_lwp_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'LWP', centered_style)
                            lwp_hour = self.is_lwp_leave(report_attendance_date, employee_id)
                            day_status = "LWP"
                            if lwp_hour < hours_per_day:
                                total_working_day += 1
                        elif self.is_short_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'SL', centered_style)
                            short_leave = self.is_short_leave(report_attendance_date, employee_id)
                            day_status = "SL"
                            if short_leave < hours_per_day:
                                total_working_day += 1
                        elif self.is_special_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'SPL', centered_style)
                            spl_hour = self.is_special_leave(report_attendance_date, employee_id)
                            day_status = "SPL"
                            if spl_hour < hours_per_day:
                                total_working_day += 1
                        elif self.is_earn_leave(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'EL', centered_style)
                            earn_hour = self.is_earn_leave(report_attendance_date, employee_id)
                            day_status = "EL"
                            if earn_hour < hours_per_day:
                                total_working_day += 1
                        elif self.is_weekend(report_attendance_date, employee_id):
                            worksheet.write(row, col, 'WH', centered_style)
                            day_status = "WH"
                        elif report_attendance_date in attendance_records:
                            status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status',
                                                                                                         False)
                            atten_status = employee_attendance['check_in'].get(report_attendance_date, {}).get(
                                'emp_status', False)
                            attendance_record = attendance_records.get(report_attendance_date, {})
                            check_in_times = attendance_record.get('check_in_datetime', [])
                            check_out_times = [time for time in
                                               attendance_records_check_out.get(report_attendance_date, []) if
                                               time is not None]
                            check_in_time = min(check_in_times) if check_in_times else None
                            check_out_time = max(check_out_times) if check_out_times else None

                            if atten_status == 'absent':
                                worksheet.write(row, col, "A", centered_style)
                                day_status = "A"
                                total_absent += 1
                            elif status == 'travel':
                                worksheet.write(row, col, 'T', centered_style)
                                day_status = "T"
                                total_working_day += 1
                            elif check_in_time and check_out_time:
                                check_in_time = format_time(check_in_time)
                                check_out_time = format_time(check_out_time)

                                duration_hours = time_diff_in_hours(check_in_time, check_out_time)
                                if duration_hours < 2 or check_out_time < shift_end_time:
                                    worksheet.write(row, col, "A", centered_style)
                                    day_status = "A"
                                    total_absent += 1
                                else:
                                    worksheet.write(row, col, 'P', centered_style)
                                    day_status = "P"
                                    total_working_day += 1
                        else:
                            worksheet.write(row, col, "A", centered_style)
                            day_status = "A"
                            total_absent += 1

                    # Append day status to the list
                    attendance_daywise_status.append({
                        'date': report_attendance_date,
                        'status': day_status
                    })

                # Calculate OT - custom work day and leave days will have OT = 0

                # Custom work day এর জন্য OT 0 হবে
                total_ot = self.count_total_ot(employee_id, self.date_from, self.date_to)

                # Worksheet
                # এ
                # লিখুন
                worksheet.write(row, 3 + len(attendance_dates), late_days, centered_style)
                worksheet.write(row, 4 + len(attendance_dates), weekend_total, centered_style)
                worksheet.write(row, 5 + len(attendance_dates), total_public_holiday, centered_style)
                worksheet.write(row, 6 + len(attendance_dates), total_cl_monthly, centered_style)
                worksheet.write(row, 7 + len(attendance_dates), total_sl_monthly, centered_style)
                worksheet.write(row, 8 + len(attendance_dates), total_lwp_monthly, centered_style)
                worksheet.write(row, 9 + len(attendance_dates), total_lieu, centered_style)
                worksheet.write(row, 10 + len(attendance_dates), total_spl_monthly, centered_style)
                worksheet.write(row, 11 + len(attendance_dates), total_earn_monthly, centered_style)

                # # Write summary columns
                # worksheet.write(row, 3 + len(attendance_dates), late_days, centered_style)
                # worksheet.write(row, 4 + len(attendance_dates), weekend_total, centered_style)
                # worksheet.write(row, 5 + len(attendance_dates), total_public_holiday, centered_style)
                # worksheet.write(row, 6 + len(attendance_dates), total_cl_monthly, centered_style)
                # worksheet.write(row, 7 + len(attendance_dates), total_sl_monthly, centered_style)
                # worksheet.write(row, 8 + len(attendance_dates), total_lwp_monthly, centered_style)
                # worksheet.write(row, 9 + len(attendance_dates), total_lieu_monthly, centered_style)
                # worksheet.write(row, 10 + len(attendance_dates), total_spl_monthly, centered_style)
                # worksheet.write(row, 11 + len(attendance_dates), total_earn_monthly, centered_style)

                # Calculate leave days from hours
                total_cl_days = total_cl_monthly / hours_per_day if hours_per_day > 0 else 0
                total_sl_days = total_sl_monthly / hours_per_day if hours_per_day > 0 else 0
                total_lwp_days = total_lwp_monthly / hours_per_day if hours_per_day > 0 else 0
                total_spl_leave_days = total_spl_monthly / hours_per_day if hours_per_day > 0 else 0
                total_earn_leave_days = total_earn_monthly / hours_per_day if hours_per_day > 0 else 0
                total_short_leave_days = total_short_leave_monthly / hours_per_day if hours_per_day > 0 else 0

                total_leave_days = total_cl_days + total_sl_days + total_lieu_monthly + total_spl_leave_days + total_earn_leave_days
                total_leave_days = round(total_leave_days, 2)

                worksheet.write(row, 12 + len(attendance_dates), total_leave_days, centered_style)
                worksheet.write(row, 13 + len(attendance_dates), total_absent, centered_style)
                worksheet.write(row, 14 + len(attendance_dates), total_working_day, centered_style)

                # ডিবাগ করার জন্য প্রিন্ট স্টেটমেন্ট যোগ করুন
                # print(
                #     f"Employee {employee_id}: SL Hours={total_sl_monthly}, Hours per day={hours_per_day}, SL Days={total_sl_days}")
                # print(f"Payable days before SL: {payable_days}")

                # Calculate payable days
                payable_days = (total_working_day + weekend_total + total_public_holiday +
                                total_cl_days + total_sl_days + total_lieu_monthly +
                                total_spl_leave_days + total_earn_leave_days)

                print(f"Payable days after SL: {payable_days}")
                initial_payable = total_days - total_absent - total_lwp_days

                if payable_days > total_days:
                    payable_days = total_days

                if initial_payable < payable_days:
                    payable_days = initial_payable

                # Deduct for late days (3 late days = 1 day deduction)
                if late_days >= 3:
                    deduct = late_days // 3
                    payable_days = payable_days - deduct

                worksheet.write(row, 15 + len(attendance_dates), int(payable_days), centered_style)
                worksheet.write(row, 16 + len(attendance_dates), total_ot, centered_style)

                row += 1

                # Prepare attendance details for return
                attendance_details = {
                    "employee_id": employee_id,
                    "name": employee.id if employee else False,
                    "employee_name": name,
                    "department": department,
                    "designation": designation,
                    "late_days": late_days,
                    "weekend": weekend_total,
                    "festival_days": total_public_holiday,
                    "casual_leave_hour": total_cl_monthly,
                    "medical_leave_hour": total_sl_monthly,
                    "leave_without_hour": total_lwp_monthly,
                    "lieu_leave_hour": total_lieu_monthly,
                    "spl_leave_hour": total_spl_monthly,
                    "earn_leave_hour": total_earn_monthly,
                    "total_leave_days": total_leave_days,
                    "absent_days": total_absent,
                    "total_working_day": total_working_day,
                    "payable_days": payable_days,
                    "daywise_status": attendance_daywise_status,
                    "company": self.company,
                    "date_from": self.date_from,
                    "date_to": self.date_to
                }
                all_employee_attendance_details.append(attendance_details)

        # Save workbook
        output = BytesIO()
        workbook.save(output)
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'monthly_all_employee_attendance_report.xls'

        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'monthly.employee.attendance.wizard',
            'target': 'new',
            'res_id': self.id,
            "attendance_details": all_employee_attendance_details,
        }

    # def monthly_all_employee_attendance_generate(self):
    #     # Get all employee data from hr.employee model
    #     total_days = self.calculate_total_days(self.date_from, self.date_to)
    #     employee_domain = [
    #         ('company_id', '=', self.company.id), ('contract_ids.state', '=', 'open'),
    #     ]
    #     if self.department:
    #         employee_domain.append(('department_id', '=', self.department.id))
    #     employees = self.env['hr.employee'].sudo().search(employee_domain)
    #     all_employee_attendance_details = []
    #     # Create a dictionary to store attendance status for all employees
    #     employees_attendance = {}
    #     for employee in employees:
    #         employee_id = employee.employee_id_serial
    #         name = employee.name
    #         designation = employee.job_title
    #         department = employee.department_id.name
    #         join_date = employee.initial_employment_date
    #         employees_attendance[employee_id] = {
    #             'employeeId': employee_id,
    #             'name': name,
    #             'designation': designation,
    #             'department': department,
    #             'join_date': join_date,
    #             'check_in': {},
    #             'check_out': {},
    #             'late': 0,
    #         }
    #
    #     domain = [
    #         ('check_in', '>=', self.date_from),
    #         ('check_in', '<=', self.date_to),
    #         ('employee_id.company_id', '=', self.company.id)
    #     ]
    #     if self.department:
    #         domain.append(('employee_id.department_id', '=', self.department.id))
    #     atten = self.env['hr.attendance'].sudo().search(domain)
    #     # Only consider departments that belong to the selected company
    #     department_domain = [('company_id', '=', self.company.id)]
    #     departments = self.env['hr.department'].sudo().search(department_domain)
    #     # employees_attendance = {}
    #     leave_domain = [
    #         ('date_from', '>=', self.date_from),
    #         ('date_to', '<=', self.date_to)
    #     ]
    #     if self.department:
    #         leave_domain.append(('employee_id.department_id', '=', self.department.id))
    #     leave_records = self.env['hr.leave'].sudo().search(leave_domain)
    #     # local_tz = pytz.timezone('Asia/Dhaka')
    #     total_ot = 0
    #     for rec in atten:
    #         employee_id = rec.employee_id.employee_id_serial
    #         join_date = rec.employee_id.initial_employment_date
    #         name = rec.employee_id.name
    #         designation = rec.employee_id.job_title
    #         department = rec.employee_id.department_id.name
    #         # check_in_localized = rec.check_in.replace(tzinfo=timezone.utc).astimezone(local_tz)
    #         check_in_localized = rec.check_in
    #         check_out_localized = rec.check_out
    #         check_in_datetime = check_in_localized.strftime('%H:%M:%S')
    #         check_out_datetime = check_out_localized.strftime('%H:%M:%S') if check_out_localized else None
    #         check_in_date = check_in_localized.strftime('%d-%m-%y')
    #         late = rec.late_check_in
    #         late_approved = rec.late_approve
    #         late_adjusted = rec.late_adjusted
    #         status = rec.emp_status
    #         if employee_id in employees_attendance:
    #             if check_in_date not in employees_attendance[employee_id]['check_in']:
    #                 employees_attendance[employee_id]['check_in'][check_in_date] = {
    #                     'check_in_datetime': [check_in_datetime], 'status': status}
    #             else:
    #                 employees_attendance[employee_id]['check_in'][check_in_date]['check_in_datetime'].append(
    #                     check_in_datetime)
    #             # Handle check_out times
    #             if check_in_date not in employees_attendance[employee_id]['check_out']:
    #                 employees_attendance[employee_id]['check_out'][check_in_date] = [check_out_datetime]
    #             else:
    #                 employees_attendance[employee_id]['check_out'][check_in_date].append(check_out_datetime)
    #
    #             if not (late_approved or late_adjusted):
    #                     employees_attendance[employee_id]['late'] += 1 if late else 0
    #     ########
    #     for leave in leave_records:
    #         if leave.state == 'validate':
    #             employee_id = leave.employee_id.employee_id_serial
    #             # employeeid = leave.employee_id.id
    #             leave_type = leave.holiday_status_id.name
    #             # leave_quantity = leave.number_of_days
    #             leave_quantity = leave.leave_hours
    #             if employee_id in employees_attendance:
    #                 if 'leaves' not in employees_attendance[employee_id]:
    #                     employees_attendance[employee_id]['leaves'] = {
    #                         'casual_leave': 0,
    #                         'sick_leave': 0,
    #                         'lwp': 0,
    #                         'lieu_leave': 0,
    #                         'special_leave': 0,
    #                         'short_leave': 0,
    #                         'total_leave': 0,
    #                     }
    #                 if leave_type == 'Casual Leave':
    #                     employees_attendance[employee_id]['leaves']['casual_leave'] += leave_quantity
    #                 elif leave_type == 'Sick Leave':
    #                     employees_attendance[employee_id]['leaves']['sick_leave'] += leave_quantity
    #                 elif leave_type == 'Leave Without Pay':
    #                     employees_attendance[employee_id]['leaves']['lwp'] += leave_quantity
    #                 elif leave_type == 'Lieu Leave':
    #                     employees_attendance[employee_id]['leaves']['lieu_leave'] += leave_quantity
    #                 elif leave_type == 'Special Leave':
    #                     employees_attendance[employee_id]['leaves']['special_leave'] += leave_quantity
    #                 elif leave_type == 'Short Leave':
    #                     employees_attendance[employee_id]['leaves']['short_leave'] += leave_quantity
    #                 employees_attendance[employee_id]['leaves']['total_leave'] += leave_quantity
    #             else:
    #                 print(f"Employee {employee_id} not found in attendance data.")
    #     #######
    #     # ---------- department and designation priority sorting -------------------
    #     result = sorted(list(employees_attendance.values()), key=lambda x: (
    #         self.get_department_priority(x['department'], departments),
    #         self.get_job_designation_priority(x['designation'], x['department'])
    #     ))
    #
    #     print("employees_attendance", employees_attendance)
    #     workbook = xlwt.Workbook(encoding='utf-8')
    #     worksheet = workbook.add_sheet('Monthly All Employee Attendance Report')
    #     # attendance_dates = sorted(set([att_date for emp_att in result for att_date in emp_att['check_in']]))
    #     date_range_list = [self.date_from + timedelta(days=i) for i in range((self.date_to - self.date_from).days + 1)]
    #     attendance_dates = [date.strftime('%d-%m-%y') for date in date_range_list]
    #     attendance_day = [date.strftime('%d') for date in date_range_list]
    #     # Add report title, address and date range
    #     title_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
    #     department_style = xlwt.easyxf('font: bold on; align: vert center, horiz left')
    #     num_columns = 5 + len(attendance_dates) + 9 - 1
    #     # Add company name and address
    #     active_company = self.company
    #     company_name = active_company.name
    #     street = active_company.street
    #     street2 = active_company.street2
    #     city = active_company.city
    #     # state = active_company.state_id.name
    #     country = active_company.country_id.name
    #     # Build the company address
    #     company_address = f"{street}, {street2}, {city}, {country}"
    #     worksheet.write_merge(0, 0, 0, num_columns, company_name, title_style)
    #     worksheet.write_merge(1, 1, 0, num_columns, company_address, title_style)
    #     month_name = self.date_to.strftime('%B %Y')
    #     date_range = f"{self.date_from.strftime('%d-%m-%Y')} to {self.date_to.strftime('%d-%m-%Y')} \t ({month_name}) \n Monthly Attendance Report "
    #     worksheet.write_merge(2, 2, 0, num_columns, date_range, title_style)
    #     date_range_row_height = 600
    #     worksheet.row(2).height_mismatch = True
    #     worksheet.row(2).height = date_range_row_height
    #     header_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center;')
    #     header_style.font.height = 0x090
    #     centered_style = xlwt.easyxf('align:vertical center, horizontal center;')
    #     worksheet.col(2).width = 5000
    #     designation_style = xlwt.easyxf('align:vertical center, horizontal center;')
    #     designation_style.alignment.wrap = 1
    #     worksheet.col(1).width = 5000
    #     name_style = xlwt.easyxf('align:vertical center, horizontal center;')
    #     name_style.alignment.wrap = 1
    #     new_column_index = 3 + len(attendance_dates)  # column for late days
    #     worksheet.col(new_column_index).width = 800  # column for late days
    #     late_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on; ')
    #     late_format.font.height = 0x090
    #     new_column_index = 4 + len(attendance_dates)  # column for WH
    #     worksheet.col(new_column_index).width = 950  # column for WH
    #     new_column_index = 5 + len(attendance_dates)  # column for FH
    #     worksheet.col(new_column_index).width = 900  # column for FH
    #     new_column_index = 6 + len(attendance_dates)  # column for CL
    #     worksheet.col(new_column_index).width = 900  # column for CL
    #     new_column_index = 7 + len(attendance_dates)  # column for SL
    #     worksheet.col(new_column_index).width = 900  # column for SL
    #     new_column_index = 8 + len(attendance_dates)  # column for LWP
    #     worksheet.col(new_column_index).width = 900  # column for LWP
    #     new_column_index = 9 + len(attendance_dates)  # column for lieu
    #     worksheet.col(new_column_index).width = 900  # column for lieu
    #     new_column_index = 10 + len(attendance_dates)  # column for total leave
    #     worksheet.col(new_column_index).width = 900  # column for total leave
    #     new_column_index = 11 + len(attendance_dates)  # column for absent
    #     worksheet.col(new_column_index).width = 900  # column for absent
    #     new_column_index = 12 + len(attendance_dates)  # column for twd
    #     worksheet.col(new_column_index).width = 900  # column for twd
    #     new_column_index = 13 + len(attendance_dates)  # column for payable days
    #     worksheet.col(new_column_index).width = 900  # column for payable days
    #     leave_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on;')
    #     leave_format.font.height = 0x090
    #     date_style = xlwt.easyxf(num_format_str='dd-mm-yyyy')
    #     # Adjust row numbers for headers and data
    #     header_row = 3
    #     data_start_row = 4
    #     worksheet.write(header_row, 0, 'ID', header_style)
    #     worksheet.write(header_row, 1, 'Name', header_style)
    #     worksheet.write(header_row, 2, 'Designation', header_style)
    #     # worksheet.write(header_row, 3, 'Department', header_style)
    #     # worksheet.write(header_row, 4, 'Join Date', header_style)
    #     ##########
    #     num_leave_columns = 3
    #     num_columns += num_leave_columns
    #     worksheet.write(header_row, 3 + len(attendance_dates), 'Late Days', late_format)  # New column
    #     # as per text length row height will be increase
    #     row_height = 1100
    #     worksheet.row(header_row).height_mismatch = True
    #     worksheet.row(header_row).height = row_height
    #     worksheet.write(header_row, 4 + len(attendance_dates), 'WH', header_style)  # New column
    #     worksheet.write(header_row, 5 + len(attendance_dates), 'FH', header_style)  # New column
    #     worksheet.write(header_row, 6 + len(attendance_dates), 'CL(Hour)', leave_format)
    #     worksheet.write(header_row, 7 + len(attendance_dates), 'ML(Hour)', leave_format)
    #     worksheet.write(header_row, 8 + len(attendance_dates), 'LWP(Hour)', leave_format)
    #     worksheet.write(header_row, 9 + len(attendance_dates), 'Lieu', leave_format)
    #     worksheet.write(header_row, 10 + len(attendance_dates), 'SPL', leave_format)
    #     worksheet.write(header_row, 11 + len(attendance_dates), 'EL', leave_format)
    #     worksheet.write(header_row, 12 + len(attendance_dates), 'Total Leave(D)', leave_format)
    #     worksheet.write(header_row, 13 + len(attendance_dates), 'Absent', leave_format)
    #     worksheet.write(header_row, 14 + len(attendance_dates), 'TWD', leave_format)
    #     worksheet.write(header_row, 15 + len(attendance_dates), 'Payable Days', leave_format)
    #     worksheet.write(header_row, 16 + len(attendance_dates), 'OT', leave_format)
    #     #################
    #     # Set a fixed width for the columns starting from column index 3 (adjust as needed).
    #     fixed_column_width = 1000  # Adjust the width as needed.
    #     for i in range(3, 3 + len(attendance_dates)):
    #         worksheet.col(i).width = fixed_column_width
    #     for i, attendance_date in enumerate(attendance_dates):
    #         # day_of_month = datetime.strptime(attendance_date, '%d-%m-%y').strftime('%d')
    #         day_of_month = date_range_list[i].day
    #         worksheet.write(header_row, i + 3, day_of_month, header_style)
    #     row = data_start_row
    #     # ----
    #     # departments mapping if multi-company activated it will use selected company
    #     department_mapping = {}
    #     for department in departments:
    #         department_mapping[department.name] = department
    #
    #     department_groups = {}
    #     for employee_attendance in result:
    #         department = employee_attendance['department']
    #         if department not in department_groups:
    #             department_groups[department] = []
    #         department_groups[department].append(employee_attendance)
    #     for department, employees in department_groups.items():
    #         department_record = department_mapping.get(department)
    #         if department_record:
    #             department_priority = department_record.department_priority
    #         else:
    #             department_priority = float('inf')
    #         worksheet.write_merge(row, row, 0, num_columns - 1, department, department_style)
    #         row += 1
    #         # ----------designation priority sorting -------------------
    #         employees = sorted(employees, key=lambda x: (
    #             department_priority if department_priority != float('inf') else x['department'],
    #             self.get_job_designation_priority(x['designation'], x['department'])
    #         ))
    #         hours_per_day = 9
    #         for employee_attendance in employees:
    #             print(" employee_attendance  ;", employee_attendance)
    #             total_absent = 0
    #             total_working_day = 0
    #             total_lieu = 0
    #             total_cl = 0
    #             total_sl = 0
    #             total_lwp = 0
    #             total_short_leave = 0
    #             total_spl_leave = 0
    #             total_earn_leave = 0
    #             total_public_holiday = 0
    #             employee_id = employee_attendance['employeeId']
    #             employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
    #             if employee:
    #                 contract = employee.contract_id
    #                 if contract:
    #                     resource_calendar = contract.resource_calendar_id
    #                     if resource_calendar:
    #                         hours_per_day = resource_calendar.hours_per_day
    #                         print("Hours per day:+++++++++++++++++++++++++++++++++++++++++++++++++++++++",
    #                               hours_per_day)
    #                         # Now you can use 'hours_per_day' as needed in your calculations.
    #                     else:
    #                         print("Employee has no associated resource calendar.")
    #                 else:
    #                     print("Employee has no associated contract.")
    #             else:
    #                 print("Employee not found.")
    #             name = employee_attendance['name']
    #             print("employee name", name)
    #             designation = employee_attendance['designation']
    #             department = employee_attendance['department']
    #             department_record = department_mapping.get(department)
    #             if department_record:
    #                 department_priority = department_record.department_priority
    #             else:
    #                 department_priority = float('inf')
    #             join_date = employee_attendance['join_date']
    #             attendance_records = employee_attendance['check_in']
    #             attendance_records_check_out = employee_attendance['check_out']
    #             ###########
    #             late_days = employee_attendance.get('late', 0)  # Get the total late days count
    #             deduct_weekend = self.count_deductible_weekends(employee_id, self.date_from, self.date_to)
    #             print("deduct_weekend+++++++++++++++++++++++++ ", deduct_weekend)
    #             weekend = self.count_weekends(employee_id, self.date_from, self.date_to)
    #             total_ot = self.count_total_ot(employee_id, self.date_from, self.date_to)
    #             print("total_ot---------------------------------", total_ot)
    #             weekend_total = weekend - deduct_weekend
    #             if weekend_total < 0:
    #                 weekend_total = 0
    #             public_holiday = self.get_global_leave_count(self.date_from, self.date_to)
    #             print("public holiday ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++, ", public_holiday)
    #             ###########
    #             worksheet.write(row, 0, employee_id, centered_style)
    #             worksheet.write(row, 1, name, name_style)
    #             # as per text length row height will be increase
    #             text_length = len(name)
    #             row_height = 300 * (text_length // 30)
    #             worksheet.row(row).height_mismatch = True
    #             worksheet.row(row).height = row_height
    #             worksheet.write(row, 2, designation, designation_style)
    #             # as per text length row height will be increase
    #             if not designation:
    #                 text_length = 6
    #             else:
    #                 # Calculate the length when 'designation' is True
    #                 text_length = len(designation)
    #             # text_length = len(designation)
    #             row_height = 300 * (text_length // 30)
    #             worksheet.row(row).height_mismatch = True
    #             worksheet.row(row).height = row_height
    #
    #             ##new code
    #
    #             attendance_daywise_status = []
    #             for i, report_attendance_date in enumerate(attendance_dates):
    #                 col = i + 3
    #                 day_status = ""
    #                 # Ensure the date is in the correct format
    #                 if isinstance(report_attendance_date, str):
    #                     attendance_date = datetime.strptime(report_attendance_date, '%d-%m-%y').date()
    #
    #                 # Check if the date is within the custom.day.status date range and marked as a work day
    #                 custom_day_status = self.env['custom.day.status'].search([
    #                     ('company', '=', self.company.id),
    #                     ('date_from', '<=', attendance_date),
    #                     ('date_to', '>=', attendance_date),
    #                     ('day_status', '=', 'work_day')
    #                 ], limit=1)
    #
    #                 # If it's a custom work day
    #                 if custom_day_status:
    #                     # First check for leaves
    #                     if self.is_casual_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'CL', centered_style)
    #                         cl_leave = self.casual_leave_count(employee_id)
    #                         total_cl = cl_leave
    #                         cl_hour = self.is_casual_leave(report_attendance_date, employee_id)
    #                         day_status = "CL"
    #                         if cl_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_lieu_leave(report_attendance_date, employee_id):
    #                         lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
    #                         if lieu_leave_type == 'half':
    #                             worksheet.write(row, col, 'LL(H)', centered_style)
    #                             day_status = "LL(H)"
    #                             total_working_day += 1
    #                         elif lieu_leave_type == 'full':
    #                             worksheet.write(row, col, 'LL', centered_style)
    #                             day_status = "LL"
    #                             total_lieu += 1
    #                     elif self.is_sick_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'ML', centered_style)
    #                         sl_leave = self.sick_leave_count(employee_id)
    #                         sl_hour = self.is_sick_leave(report_attendance_date, employee_id)
    #                         total_sl = sl_leave
    #                         day_status = "ML"
    #                         if sl_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_lwp_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'LWP', centered_style)
    #                         lwp_leave_count = self.lwp_leave_count(employee_id)
    #                         lwp_leave = self.is_lwp_leave(report_attendance_date, employee_id)
    #                         total_lwp = lwp_leave_count
    #                         day_status = "LWP"
    #                         if lwp_leave < 9:
    #                             total_working_day += 1
    #                     elif self.is_short_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'SL', centered_style)
    #                         short_leave = self.is_short_leave(report_attendance_date, employee_id)
    #                         total_short_leave += short_leave
    #                         day_status = "SL"
    #                         if short_leave < 9:
    #                             total_working_day += 1
    #                     elif self.is_special_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'SPL', centered_style)
    #                         spl_leave = self.special_leave_count(employee_id)
    #                         total_spl_leave = spl_leave
    #                         spl_hour = self.is_special_leave(report_attendance_date, employee_id)
    #                         day_status = "SPL"
    #                         if spl_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_earn_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'EL', centered_style)
    #                         earn_leave = self.earn_leave_count(employee_id)
    #                         total_earn_leave = earn_leave
    #                         earn_hour = self.is_earn_leave(report_attendance_date, employee_id)
    #                         day_status = "EL"
    #                         if earn_hour < 9:
    #                             total_working_day += 1
    #                     # Check attendance records only if not on leave
    #                     elif report_attendance_date in attendance_records:
    #                         status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status',
    #                                                                                                      False)
    #                         atten_status = employee_attendance['check_in'].get(report_attendance_date, {}).get(
    #                             'emp_status', False)
    #                         attendance_record = attendance_records.get(report_attendance_date, {})
    #                         check_in_times = attendance_record.get('check_in_datetime', [])
    #                         check_out_times = [time for time in
    #                                            attendance_records_check_out.get(report_attendance_date, []) if
    #                                            time is not None]
    #                         check_in_time = min(check_in_times) if check_in_times else None
    #                         check_out_time = max(check_out_times) if check_out_times else None
    #
    #                         if atten_status == 'absent':
    #                             worksheet.write(row, col, "A", centered_style)
    #                             day_status = "A"
    #                             total_absent += 1
    #                         elif status == 'travel':
    #                             worksheet.write(row, col, 'T', centered_style)
    #                             day_status = "T"
    #                             total_working_day += 1
    #                         elif check_in_time and check_out_time:
    #                             duration_hours = time_diff_in_hours(check_in_time, check_out_time)
    #                             if duration_hours < 2 or check_out_time < shift_end_time:
    #                                 worksheet.write(row, col, "A", centered_style)
    #                                 day_status = "A"
    #                                 total_absent += 1
    #                             else:
    #                                 worksheet.write(row, col, 'P', centered_style)
    #                                 day_status = "P"
    #                                 total_working_day += 1
    #                     else:
    #                         # Employee is absent on a work day
    #                         worksheet.write(row, col, 'A', centered_style)
    #                         day_status = "A"
    #                         total_absent += 1
    #                 # If not a custom work day, use existing logic
    #                 else:
    #                     if self.is_executive_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'EOL', centered_style)
    #                         total_public_holiday += 1
    #                         day_status = "EOL"
    #                     elif self.is_global_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'FH', centered_style)
    #                         total_public_holiday += 1
    #                         day_status = "FH"
    #                     elif self.is_casual_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'CL', centered_style)
    #                         cl_leave = self.casual_leave_count(employee_id)
    #                         total_cl = cl_leave
    #                         cl_hour = self.is_casual_leave(report_attendance_date, employee_id)
    #                         day_status = "CL"
    #                         if cl_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_lieu_leave(report_attendance_date, employee_id):
    #                         lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
    #                         if lieu_leave_type == 'half':
    #                             worksheet.write(row, col, 'LL(H)', centered_style)
    #                             day_status = "LL(H)"
    #                             total_working_day += 1
    #                         elif lieu_leave_type == 'full':
    #                             worksheet.write(row, col, 'LL', centered_style)
    #                             day_status = "LL"
    #                             total_lieu += 1
    #                     elif self.is_sick_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'ML', centered_style)
    #                         sl_leave = self.sick_leave_count(employee_id)
    #                         sl_hour = self.is_sick_leave(report_attendance_date, employee_id)
    #                         total_sl = sl_leave
    #                         day_status = "ML"
    #                         if sl_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_lwp_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'LWP', centered_style)
    #                         lwp_leave_count = self.lwp_leave_count(employee_id)
    #                         lwp_leave = self.is_lwp_leave(report_attendance_date, employee_id)
    #                         total_lwp = lwp_leave_count
    #                         day_status = "LWP"
    #                         if lwp_leave < 9:
    #                             total_working_day += 1
    #                     elif self.is_short_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'SL', centered_style)
    #                         short_leave = self.is_short_leave(report_attendance_date, employee_id)
    #                         total_short_leave += short_leave
    #                         day_status = "SL"
    #                         if short_leave < 9:
    #                             total_working_day += 1
    #                     elif self.is_special_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'SPL', centered_style)
    #                         spl_leave = self.special_leave_count(employee_id)
    #                         total_spl_leave = spl_leave
    #                         spl_hour = self.is_special_leave(report_attendance_date, employee_id)
    #                         day_status = "SPL"
    #                         if spl_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_earn_leave(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'EL', centered_style)
    #                         earn_leave = self.earn_leave_count(employee_id)
    #                         total_earn_leave = earn_leave
    #                         earn_hour = self.is_earn_leave(report_attendance_date, employee_id)
    #                         day_status = "EL"
    #                         if earn_hour < 9:
    #                             total_working_day += 1
    #                     elif self.is_weekend(report_attendance_date, employee_id):
    #                         worksheet.write(row, col, 'WH', centered_style)
    #                         day_status = "WH"
    #                     elif report_attendance_date in attendance_records:
    #                         status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status',
    #                                                                                                      False)
    #                         atten_status = employee_attendance['check_in'].get(report_attendance_date, {}).get(
    #                             'emp_status', False)
    #                         attendance_record = attendance_records.get(report_attendance_date, {})
    #                         check_in_times = attendance_record.get('check_in_datetime', [])
    #                         check_out_times = [time for time in
    #                                            attendance_records_check_out.get(report_attendance_date, []) if
    #                                            time is not None]
    #                         check_in_time = min(check_in_times) if check_in_times else None
    #                         check_out_time = max(check_out_times) if check_out_times else None
    #
    #                         if atten_status == 'absent':
    #                             worksheet.write(row, col, "A", centered_style)
    #                             day_status = "A"
    #                             total_absent += 1
    #                         elif status == 'travel':
    #                             worksheet.write(row, col, 'T', centered_style)
    #                             day_status = "T"
    #                             total_working_day += 1
    #                         elif check_in_time and check_out_time:
    #                             duration_hours = time_diff_in_hours(check_in_time, check_out_time)
    #                             if duration_hours < 2 or check_out_time < shift_end_time:
    #                                 worksheet.write(row, col, "A", centered_style)
    #                                 day_status = "A"
    #                                 total_absent += 1
    #                             else:
    #                                 worksheet.write(row, col, 'P', centered_style)
    #                                 day_status = "P"
    #                                 total_working_day += 1
    #                     else:
    #                         worksheet.write(row, col, "A", centered_style)
    #                         day_status = "A"
    #                         total_absent += 1
    #
    #                 # Append day status to the list
    #                 attendance_daywise_status.append({
    #                     'date': report_attendance_date,
    #                     'status': day_status
    #                 })
    #                 ##
    #
    #             ########
    #             # attendance_daywise_status = []
    #             # for i, report_attendance_date in enumerate(attendance_dates):
    #             #     col = i + 3
    #             #     day_status = ""
    #             #     # Ensure the date is in the correct format
    #             #     if isinstance(report_attendance_date, str):
    #             #         attendance_date = datetime.strptime(report_attendance_date, '%d-%m-%y').date()
    #             #     # Check if the date is within the custom.day.status date range and marked as a work day
    #             #     custom_day_status = self.env['custom.day.status'].search([
    #             #         ('company', '=', self.company.id),  # Filter by company
    #             #         ('date_from', '<=', attendance_date),
    #             #         ('date_to', '>=', attendance_date),
    #             #         ('day_status', '=', 'work_day')  # Only consider work_day status
    #             #     ], limit=1)
    #             #
    #             #     if custom_day_status:
    #             #         # If the day is marked as a work day in custom.day.status, treat it as a work day
    #             #         if report_attendance_date in attendance_records:
    #             #             # Employee is present
    #             #             worksheet.write(row, col, 'P', centered_style)
    #             #             day_status = "P"
    #             #             total_working_day += 1
    #             #         else:
    #             #             # Employee is absent
    #             #             worksheet.write(row, col, 'A', centered_style)
    #             #             day_status = "A"
    #             #             total_absent += 1
    #             #     else:
    #             #         if self.is_executive_leave(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'EOL', centered_style)
    #             #             total_public_holiday += 1
    #             #             day_status = "EOL"
    #             #         elif self.is_global_leave(report_attendance_date, employee_id):  # Check for global leave
    #             #             worksheet.write(row, col, 'FH', centered_style)
    #             #             total_public_holiday += 1
    #             #             day_status = "FH"
    #             #         elif self.is_casual_leave(report_attendance_date, employee_id):  # Provide the employee_id
    #             #             worksheet.write(row, col, 'CL', centered_style)
    #             #             cl_leave = self.casual_leave_count(employee_id)
    #             #             total_cl = cl_leave
    #             #             cl_hour = self.is_casual_leave(report_attendance_date, employee_id)
    #             #             day_status = "CL"
    #             #             if cl_hour < 9:
    #             #                 total_working_day += 1
    #             #         elif self.is_lieu_leave(report_attendance_date, employee_id):  # Provide the employee_id
    #             #             # worksheet.write(row, col, 'LL', centered_style)
    #             #             # total_lieu += 1
    #             #             lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
    #             #             if lieu_leave_type == 'half':
    #             #                 worksheet.write(row, col, 'LL(H)', centered_style)
    #             #                 day_status = "LL(H)"
    #             #                 total_working_day += 1
    #             #             elif lieu_leave_type == 'full':
    #             #                 worksheet.write(row, col, 'LL', centered_style)
    #             #                 day_status = "LL"
    #             #                 total_lieu += 1
    #             #         elif self.is_sick_leave(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'ML', centered_style)
    #             #             sl_leave = self.sick_leave_count(employee_id)
    #             #             sl_hour = self.is_sick_leave(report_attendance_date, employee_id)
    #             #             total_sl = sl_leave
    #             #             day_status = "ML"
    #             #             if sl_hour < 9:
    #             #                 total_working_day += 1
    #             #         elif self.is_lwp_leave(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'LWP', centered_style)
    #             #             lwp_leave_count = self.lwp_leave_count(employee_id)
    #             #             lwp_leave = self.is_lwp_leave(report_attendance_date, employee_id)
    #             #             total_lwp = lwp_leave_count
    #             #             day_status = "LWP"
    #             #             if lwp_leave < 9:
    #             #                 total_working_day += 1
    #             #         elif self.is_short_leave(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'SL', centered_style)
    #             #             short_leave = self.is_short_leave(report_attendance_date, employee_id)
    #             #             total_short_leave += short_leave
    #             #             day_status = "SL"
    #             #             if short_leave < 9:
    #             #                 total_working_day += 1
    #             #         elif self.is_special_leave(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'SPL', centered_style)
    #             #             spl_leave = self.special_leave_count(employee_id)
    #             #             total_spl_leave = spl_leave
    #             #             spl_hour = self.is_special_leave(report_attendance_date, employee_id)
    #             #             day_status = "SPL"
    #             #             if spl_hour < 9:
    #             #                 total_working_day += 1
    #             #         elif self.is_earn_leave(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'EL', centered_style)
    #             #             earn_leave = self.earn_leave_count(employee_id)
    #             #             total_earn_leave = earn_leave
    #             #             earn_hour = self.is_earn_leave(report_attendance_date, employee_id)
    #             #             day_status = "EL"
    #             #             if earn_hour < 9:
    #             #                 total_working_day += 1
    #             #         elif self.is_weekend(report_attendance_date, employee_id):
    #             #             worksheet.write(row, col, 'WH', centered_style)
    #             #             day_status = "WH"
    #             #         elif report_attendance_date in attendance_records:
    #             #             status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status', False)
    #             #             atten_status = employee_attendance['check_in'].get(report_attendance_date, {}).get('emp_status', False)
    #             #             attendance_record = attendance_records.get(report_attendance_date, {})
    #             #             check_in_times = attendance_record.get('check_in_datetime', [])
    #             #             # check_out_times = attendance_records_check_out.get(report_attendance_date, [])
    #             #             check_out_times = [time for time in attendance_records_check_out.get(report_attendance_date, []) if time is not None]
    #             #             check_in_time = min(check_in_times) if check_in_times else None
    #             #             check_out_time = max(check_out_times) if check_out_times else None
    #             #
    #             #             def time_diff_in_hours(start_time, end_time):
    #             #                 """Calculate the difference between two times in hours."""
    #             #                 start_time = datetime.strptime(start_time, "%H:%M:%S").time()
    #             #                 end_time = datetime.strptime(end_time, "%H:%M:%S").time()
    #             #                 start_seconds = start_time.hour * 3600 + start_time.minute * 60 + start_time.second
    #             #                 end_seconds = end_time.hour * 3600 + end_time.minute * 60 + end_time.second
    #             #                 diff_seconds = end_seconds - start_seconds
    #             #                 if diff_seconds < 0:  # Handle overnight shifts
    #             #                     diff_seconds += 24 * 3600
    #             #                 return diff_seconds / 3600
    #             #
    #             #             def format_time(time_str):
    #             #                     # Ensure time string is in HH:MM:SS format
    #             #                     if time_str:
    #             #                         return time_str.zfill(8)  # Pad with leading zeros if needed
    #             #                     return "00:00:00"
    #             #             if employee.employee_shift:
    #             #                 shift_end_time = self.get_shift_end_time(employee.id, report_attendance_date)
    #             #                 shift_end_time = str(shift_end_time)
    #             #                 shift_end_time = format_time(shift_end_time)
    #             #             else:
    #             #                 # Fetch custom out punch time based on company and date range
    #             #                 custom_out_punch = self.env['custom.out.punch.time'].search([
    #             #                     ('company', '=', self.company.id),  # Filter by company
    #             #                     ('date_from', '<=', attendance_date),
    #             #                     ('date_to', '>=', attendance_date)
    #             #                 ], limit=1, order="date_from DESC")  # Get the latest entry
    #             #
    #             #                 if custom_out_punch:
    #             #                     # Convert the float value to a time string (e.g., 17.5 -> "17:30")
    #             #                     out_punch_time_float = custom_out_punch.out_punch_time
    #             #                     hours = int(out_punch_time_float)
    #             #                     minutes = int((out_punch_time_float - hours) * 60)
    #             #                     shift_end_time = f"{hours:02d}:{minutes:02d}:00"
    #             #                 else:
    #             #                     shift_end_time = "17:00:00"  # Default fallback
    #             #                 # shift_end_time = "15:30"  # Default fallback
    #             #             shift_end_time = format_time(shift_end_time)
    #             #             if atten_status == 'absent':
    #             #                 worksheet.write(row, col, "A", centered_style)
    #             #                 day_status = "A"
    #             #                 total_absent += 1
    #             #             if status == 'travel':
    #             #                 worksheet.write(row, col, 'T', centered_style)
    #             #                 day_status = "T"
    #             #                 total_working_day += 1
    #             #             elif check_in_time and check_out_time:
    #             #                 duration_hours = time_diff_in_hours(check_in_time, check_out_time)
    #             #                 if duration_hours < 2 or check_out_time < shift_end_time:
    #             #                     worksheet.write(row, col, "A", centered_style)
    #             #                     day_status = "A"
    #             #                     total_absent += 1
    #             #                 else:
    #             #                     worksheet.write(row, col, 'P', centered_style)
    #             #                     day_status = "P"
    #             #                     total_working_day += 1
    #             #         else:
    #             #             worksheet.write(row, col, "A", centered_style)
    #             #             day_status = "A"
    #             #             total_absent += 1
    #             #         # Append day status to the list
    #             #         attendance_daywise_status.append({
    #             #             'date': report_attendance_date,
    #             #             'status': day_status
    #             #         })
    #             worksheet.write(row, 3 + len(attendance_dates), late_days, centered_style)
    #             worksheet.write(row, 4 + len(attendance_dates), weekend_total, centered_style)
    #             worksheet.write(row, 5 + len(attendance_dates), total_public_holiday, centered_style)
    #             worksheet.write(row, 6 + len(attendance_dates), total_cl, centered_style)
    #             worksheet.write(row, 7 + len(attendance_dates), total_sl, centered_style)
    #             worksheet.write(row, 8 + len(attendance_dates), total_lwp, centered_style)
    #             worksheet.write(row, 9 + len(attendance_dates), total_lieu, centered_style)
    #             worksheet.write(row, 10 + len(attendance_dates), total_spl_leave, centered_style)
    #             worksheet.write(row, 11 + len(attendance_dates), total_earn_leave, centered_style)
    #             total_cl_days = total_cl / hours_per_day  # here hours_per_day is this employee Working Schedule hours
    #             total_lwp_days = total_lwp / hours_per_day  # here hours_per_day is this employee Working Schedule hours
    #             total_sl_days = total_sl / hours_per_day  # here hours_per_day is this employee Working Schedule hours
    #             total_lieu_days = total_lieu  # here hours_per_day is this employee Working Schedule hours
    #             total_spl_leave_days = total_spl_leave / hours_per_day  # here hours_per_day is this employee Working Schedule hours
    #             total_earn_leave_days = total_earn_leave / hours_per_day
    #             total_short_leave_days = total_short_leave / hours_per_day
    #             total_leave = total_cl_days + total_sl_days + total_lieu_days + total_spl_leave_days + total_earn_leave_days
    #             total_leave = "{:.2f}".format(total_leave)
    #             # a = self.is_leave_total(employee_id)
    #             worksheet.write(row, 12 + len(attendance_dates), total_leave, centered_style)
    #             worksheet.write(row, 13 + len(attendance_dates), total_absent, centered_style)
    #             worksheet.write(row, 14 + len(attendance_dates), total_working_day, centered_style)
    #             payable_days = total_working_day + weekend_total + total_public_holiday + total_cl_days + int(
    #                 total_sl_days) + total_lieu_days + total_spl_leave_days + int(total_earn_leave_days)
    #             initial_payable = total_days - total_absent - total_lwp_days
    #             if payable_days > total_days:
    #                 payable_days = total_days
    #             if initial_payable < payable_days:
    #                 payable_days = initial_payable
    #             if late_days >= 3:
    #                 deduct = late_days // 3
    #                 payable_days = payable_days - deduct
    #             worksheet.write(row, 15 + len(attendance_dates), int(payable_days), centered_style)
    #             worksheet.write(row, 16 + len(attendance_dates), total_ot, centered_style)
    #             row += 1
    #             attendance_details = {
    #                 "employee_id": employee_id,
    #                 "name": employee.id,
    #                 "employee_name": name,
    #                 "department": department,
    #                 "designation": designation,
    #                 "late_days": late_days,
    #                 "weekend": weekend_total,
    #                 "festival_days": total_public_holiday,
    #                 "casual_leave_hour": total_cl,
    #                 "medical_leave_hour": total_sl,
    #                 "leave_without_hour": total_lwp,
    #                 "lieu_leave_hour": total_lieu,
    #                 "spl_leave_hour": total_spl_leave,
    #                 "earn_leave_hour": total_earn_leave,
    #                 "total_leave_days": total_leave,
    #                 "absent_days": total_absent,
    #                 "total_working_day": total_working_day,
    #                 "payable_days": payable_days,
    #                 "daywise_status": attendance_daywise_status,
    #                 "company": self.company,
    #                 "date_from": self.date_from,
    #                 "date_to": self.date_to
    #             }
    #             all_employee_attendance_details.append(attendance_details)
    #     print("all details", all_employee_attendance_details)
    #     output = BytesIO()
    #     workbook.save(output)
    #     report_data = output.getvalue()
    #     output.close()
    #     excel_file = base64.b64encode(report_data)
    #     self.excel_file = excel_file
    #     self.file_name = 'monthly_all_employee_attendance_report.xls'
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'monthly.employee.attendance.wizard',
    #         'target': 'new',
    #         'res_id': self.id,
    #         "attendance_details": all_employee_attendance_details,
    #     }

    def get_days_of_month(self, date_from, date_to):
        # Ensure date_from and date_to are datetime.date objects
        if isinstance(date_from, str):
            date_from = datetime.strptime(date_from, "%Y-%m-%d").date()
        if isinstance(date_to, str):
            date_to = datetime.strptime(date_to, "%Y-%m-%d").date()
        # Generate days of the month
        return [date_from.day + i for i in range((date_to - date_from).days + 1)]

    def monthly_attendance_pdf_report(self):
        days_of_month = self.get_days_of_month(self.date_from, self.date_to)
        datas = self.monthly_all_employee_attendance_generate()
        employees_attendances = datas.get('attendance_details', [])
        company = self.company
        grouped_attendance_details = defaultdict(list)
        for attendance in employees_attendances:
            department = attendance.get('department', 'No Department')
            grouped_attendance_details[department].append(attendance)
        company_data = {
            'company_name': company.name,
            'company_street': company.street or '',
            'company_street2': company.street2 or '',
            'company_city': company.city or '',
            'company_country': company.country_id.name or '',
            'date_from': self.date_from.strftime('%B - %Y'),
            'date_to': self.date_to.strftime('%Y-%m-%d'),
        }
        return self.env.ref('corporate_hr_reports.action_monthly_attendance_pdf_report').report_action(self, data={'attendance_details': grouped_attendance_details, 'days_of_month': days_of_month, 'company_data': company_data})

    def generate_all_employee_attendance_monthly(self):
        datas = self.monthly_all_employee_attendance_generate()
        employees_attendances = datas['attendance_details']
        attendance_data = self.env['attendance.details']
        for attendance in employees_attendances:
            employee_id = attendance['employee_id']
            existing_record = self.env['attendance.details'].search([
                ('date_from', '=', self.date_from),
                ('date_to', '=', self.date_to),
                ('company', '=', self.company.id),
                ('employee_id', '=', employee_id)
            ], limit=1)
            values = {
                'employee_id': employee_id,
                'name': attendance['name'],
                'department': attendance['department'],
                'designation': attendance['designation'],
                'late_days': attendance['late_days'],
                'weekend': attendance['weekend'],
                'festival_days': attendance['festival_days'],
                'casual_leave_hour': attendance['casual_leave_hour'],
                'medical_leave_hour': attendance['medical_leave_hour'],
                'leave_without_hour': attendance['leave_without_hour'],
                'lieu_leave_hour': attendance['lieu_leave_hour'],
                'spl_leave_hour': attendance['spl_leave_hour'],
                'total_leave_days': attendance['total_leave_days'],
                'absent_days': attendance['absent_days'],
                'total_working_day': attendance['total_working_day'],
                'payable_days': attendance['payable_days'],
                'company': self.company.id,
                'date_from': self.date_from,
                'date_to': self.date_to,
            }
            if existing_record:
                existing_record.write(values)
            else:
                attendance_data.create(values)

    def get_job_designation_priority(self, designation, department_id):
        employee = self.env['hr.employee'].search([
            ('job_id.name', '=', designation),
            ('department_id', '=', department_id),
        ], limit=1)
        if employee:
            job = employee.job_id
            if job:
                return job.designation_priority
        return float('inf')

    def find_weekend_dates(self, employee_id, date_from, date_to):
        current_date = date_from
        weekend_dates = []
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        contract = employee.contract_id
        while current_date <= date_to:
            # Define weekend days based on the contract
            weekend_days = {
                'Monday': contract.monday,
                'Tuesday': contract.tuesday,
                'Wednesday': contract.wednesday,
                'Thursday': contract.thursday,
                'Friday': contract.friday,
                'Saturday': contract.saturday,
                'Sunday': contract.sunday
            }
            day_of_week = current_date.strftime('%A')
            if contract:
                # Check if the current date is a special weekend
                if employee.employee_weekend_eligible and self.is_special_weekend(current_date, day_of_week, employee):
                    weekend_dates.append(current_date.strftime('%Y-%m-%d'))
                elif not employee.employee_weekend_eligible and weekend_days.get(day_of_week, False):
                    # If it's a regular weekend day as per the contract
                    weekend_dates.append(current_date.strftime('%Y-%m-%d'))
            current_date += timedelta(days=1)
        return weekend_dates

    # main code
    # def count_deductible_weekends(self, employee_id, date_from, date_to):
    #     weekend_dates = self.find_weekend_dates(employee_id, date_from, date_to)
    #     print("weekend_dates :", weekend_dates)
    #     deduct_weekend = 0
    #     employee_contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
    #     # Check if the employee's contract has both friday and saturday set to True
    #     if employee_contract and employee_contract.friday and employee_contract.saturday:
    #         # print("Skipping logic for employee with contract on both Friday and Saturday")
    #         # return 0  # No deductions for employees with contracts on both Friday and Saturday
    #         for weekend_date in weekend_dates:
    #             previous_day = (date.fromisoformat(weekend_date) - timedelta(days=1)).strftime('%Y-%m-%d')
    #             day_before_previous = (date.fromisoformat(weekend_date) - timedelta(days=2)).strftime('%Y-%m-%d')
    #             next_day = (date.fromisoformat(weekend_date) + timedelta(days=1)).strftime('%Y-%m-%d')
    #             next_day_after = (date.fromisoformat(weekend_date) + timedelta(days=2)).strftime('%Y-%m-%d')
    #             absent_previous_day = self.is_absent_previous(employee_id, day_before_previous)
    #             absent_next_day = self.is_absent_next(employee_id, next_day)
    #             absent_next_day_after = self.is_absent_next(employee_id, next_day_after)
    #             print("absent_next_day:", absent_next_day)
    #             print("absent_next_day_after:", absent_next_day_after)
    #             # Check if both next days are absent, then deduct 1
    #             if absent_previous_day and absent_next_day_after:
    #                 deduct_weekend += 1
    #         print("deduct_weekend  :", deduct_weekend)
    #         return deduct_weekend
    #     else:
    #         for weekend_date in weekend_dates:
    #             previous_day = (date.fromisoformat(weekend_date) - timedelta(days=1)).strftime('%Y-%m-%d')
    #             print("previous_day :**************************", previous_day)
    #             next_day = (date.fromisoformat(weekend_date) + timedelta(days=1)).strftime('%Y-%m-%d')
    #             print("next_day :", next_day)
    #             absent_previous = self.is_absent_previous(employee_id, previous_day)
    #             absent_next = self.is_absent_next(employee_id, next_day)
    #             print("absent_previous  :", absent_previous)
    #             print("absent_next  :", absent_next)
    #             # Check if absent_previous returns absent or leave, and absent_next returns absent or leave
    #             if (absent_previous == 0 or absent_previous == 1) and (absent_next == 0 or absent_next == 1):
    #                 deduct_weekend += 1
    #         print("deduct_weekend  :", deduct_weekend)
    #         return deduct_weekend

    def count_deductible_weekends(self, employee_id, date_from, date_to):
        weekend_dates = self.find_weekend_dates(employee_id, date_from, date_to)
        print("weekend_dates :", weekend_dates)
        deduct_weekend = 0
        # Filter to keep only Fridays from the weekend_dates
        fridays = [wd for wd in weekend_dates if date.fromisoformat(wd).weekday() == 4]  # 4 represents Friday
        employee_contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
        # Check if the employee's contract has both Friday and Saturday set to True
        if employee_contract and employee_contract.friday and employee_contract.saturday:
            for weekend_date in fridays:
                previous_day = (date.fromisoformat(weekend_date) - timedelta(days=1)).strftime('%Y-%m-%d')
                day_before_previous = (date.fromisoformat(weekend_date) - timedelta(days=2)).strftime('%Y-%m-%d')
                next_day = (date.fromisoformat(weekend_date) + timedelta(days=1)).strftime('%Y-%m-%d')
                next_day_after = (date.fromisoformat(weekend_date) + timedelta(days=2)).strftime('%Y-%m-%d')
                # absent_previous_day = self.is_absent_previous(employee_id, day_before_previous)
                absent_previous_day = self.is_absent_previous(employee_id, previous_day)
                absent_next_day = self.is_absent_next(employee_id, next_day)
                absent_next_day_after = self.is_absent_next(employee_id, next_day_after)
                print("previous_day:", previous_day)
                print("next_day_after:", next_day_after)
                print("absent_previous_day", absent_previous_day)
                print("absent_next_day_after", absent_next_day_after)
                if absent_previous_day == 0 and absent_next_day_after == 0:
                    deduct_weekend += 2
            return deduct_weekend
        else:
            for weekend_date in weekend_dates:
                weekend_date_obj = date.fromisoformat(weekend_date)
                previous_day = (weekend_date_obj - timedelta(days=1)).strftime('%Y-%m-%d')
                next_day = (weekend_date_obj + timedelta(days=1)).strftime('%Y-%m-%d')
                absent_previous = self.is_absent_previous(employee_id, previous_day)
                absent_next = self.is_absent_next(employee_id, next_day)
                print("absent arjun", employee_contract.name)
                print("absent re arjun", absent_previous)
                print("absent next arjun", absent_next)
                # Check if absent_previous returns absent or leave, and absent_next returns absent or leave
                # if (absent_previous == 0 or absent_previous == 1) and (absent_next == 0 or absent_next == 1):
                #     deduct_weekend += 1
                if absent_previous in [0, 1] and absent_next in [0, 1]:
                    deduct_weekend += 1
        print("deduct week", deduct_weekend)
        return deduct_weekend

    def is_absent_previous(self, employee_id, attendance_date):
        absent = 0
        leave = 1
        # if employee join date is > attendance date then don't count deduct weekend
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        print("employee", employee.name)
        attendance_date_obj = date.fromisoformat(attendance_date)
        print("att date", attendance_date)
        if not employee or (
                employee.initial_employment_date and attendance_date_obj < employee.initial_employment_date):
            return None
        # ----------------------
        attendance_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('check_in', '>=', attendance_date + ' 00:00:00'),
            ('check_in', '<=', attendance_date + ' 23:59:59'),
        ]
        attendance_record = self.env['hr.attendance'].search(attendance_domain)
        print("attendance_record ", attendance_record.check_in)
        leave_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('request_date_from', '=', attendance_date),
            ('request_date_to', '=', attendance_date),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '!=', 'Lieu Leave'),
            ('number_of_hours_display', '>', 8)
        ]
        leave_records = self.env['hr.leave'].search(leave_domain)
        print("leave_records ", leave_records)
        work_location_company = employee.work_location_company
        # If no work location is set, default to self.company.id
        if not work_location_company:
            work_location_company = self.company
        domain = [
            ('date_from', '<=', attendance_date),
            ('date_to', '>=', attendance_date),
            ('resource_id', '=', False),
            ('company_id', '=', work_location_company.id),
            ('leave_type', 'in', ['public', 'executive']),
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        print("global_leave ", global_leave)
        if not attendance_record and not leave_records and not global_leave:
            return absent
        if not attendance_record and leave_records:
            return leave

    def is_absent_next(self, employee_id, attendance_date):
        absent = 0
        leave = 1
        # if employee join date is > attendance date then don't count deduct weekend
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        attendance_date_obj = date.fromisoformat(attendance_date)
        if not employee or (
                employee.initial_employment_date and attendance_date_obj < employee.initial_employment_date):
            return None
        # ------------------------
        attendance_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('check_in', '>=', attendance_date + ' 00:00:00'),
            ('check_in', '<=', attendance_date + ' 23:59:59'),
        ]
        attendance_record = self.env['hr.attendance'].search(attendance_domain)
        print("attendance n", attendance_record)
        leave_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('request_date_from', '=', attendance_date),
            ('request_date_to', '=', attendance_date),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '!=', 'Lieu Leave'),
            ('number_of_hours_display', '>', 8)
        ]
        leave_records = self.env['hr.leave'].search(leave_domain)
        work_location_company = employee.work_location_company
        # If no work location is set, default to self.company.id
        if not work_location_company:
            work_location_company = self.company
        domain = [
            ('date_from', '<=', attendance_date),
            ('date_to', '>=', attendance_date),
            ('resource_id', '=', False),
            ('company_id', '=', work_location_company.id),
            ('leave_type', 'in', ['public', 'executive']),
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        print("global_leave ", global_leave)
        if not attendance_record and not leave_records and not global_leave:
            return absent
        if not attendance_record and leave_records:
            return leave

    def count_total_ot(self, employee_id_serial, date_from, date_to):
        total_ot = 0
        attendance = self.env['hr.attendance'].search([('employee_id.employee_id_serial', '=', employee_id_serial),
                                                       ('check_in', '>=', date_from),
                                                       ('check_in', '<=', date_to)])

        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id_serial)], limit=1)
        if not employee:
            return 0

        for rec in attendance:
            attendance_date = rec.check_in.date()
            date_str = attendance_date.strftime('%d-%m-%y')

            # Check if this date is a custom work day
            custom_work_day = self.env['custom.day.status'].search([
                ('company', '=', employee.company_id.id),
                ('date_from', '<=', attendance_date),
                ('date_to', '>=', attendance_date),
                ('day_status', '=', 'work_day')
            ], limit=1)

            # If it's a custom work day, OT = 0
            if custom_work_day:
                continue  # Skip OT for custom work days

            # Check if this date is a leave day
            is_leave = False

            # Casual leave check
            if self.is_casual_leave(date_str, employee_id_serial) > 0:
                is_leave = True

            # Sick leave check
            if self.is_sick_leave(date_str, employee_id_serial) > 0:
                is_leave = True

            # LWP leave check
            if self.is_lwp_leave(date_str, employee_id_serial) > 0:
                is_leave = True

            # Short leave check
            if self.is_short_leave(date_str, employee_id_serial) > 0:
                is_leave = True

            # Special leave check
            if self.is_special_leave(date_str, employee_id_serial) > 0:
                is_leave = True

            # Earn leave check
            if self.is_earn_leave(date_str, employee_id_serial) > 0:
                is_leave = True

            # Lieu leave check
            if self.is_lieu_leave(date_str, employee_id_serial):
                is_leave = True

            # Only add OT if it's NOT a custom work day and NOT a leave day
            if not is_leave:
                total_ot += rec.ot_hour if rec.ot_hour else 0

        return total_ot
    #previous ot count code

    # def count_total_ot(self, employee_id_serial, date_from, date_to):
    #     total_ot = 0
    #     attendance = self.env['hr.attendance'].search([('employee_id.employee_id_serial', '=', employee_id_serial),
    #                                                    ('check_in', '>=', date_from),
    #                                                    ('check_in', '<=', date_to)])
    #     for rec in attendance:
    #         total_ot += rec.ot_hour
    #     return total_ot

    def count_weekends(self, employee_id, date_from, date_to):
        count = 0
        current_date = date_from
        contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)])
        emp_contract = contract.contract_id
        while current_date <= date_to:
            # contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)])
            initial_employment_date = contract.initial_employment_date
            end_date_of_contract = contract.end_date_of_contract
            if (initial_employment_date and initial_employment_date > current_date) or \
                    (end_date_of_contract and end_date_of_contract < current_date):
                # If the current date is outside the contract period, skip counting weekends
                current_date += timedelta(days=1)
                continue
            day_of_week = current_date.strftime("%A")
            # Define weekend days based on contract
            weekend_days = {
                'Monday': emp_contract.monday,
                'Tuesday': emp_contract.tuesday,
                'Wednesday': emp_contract.wednesday,
                'Thursday': emp_contract.thursday,
                'Friday': emp_contract.friday,
                'Saturday': emp_contract.saturday,
                'Sunday': emp_contract.sunday
            }
            # Check if the current date is a special weekend day
            if contract.employee_weekend_eligible and self.is_special_weekend(current_date, day_of_week, contract):
                count += 1
            elif not contract.employee_weekend_eligible and weekend_days.get(day_of_week, False):
                # If it's a regular weekend day as per the contract
                count += 1
            current_date += timedelta(days=1)
        return count

    def get_global_leave_count(self, date_from, date_to):
        date_from_datetime = datetime.combine(date_from, datetime.min.time())
        date_to_datetime = datetime.combine(date_to, datetime.max.time())

        domain = [
            ('date_from', '<=', date_to_datetime),
            ('date_to', '>=', date_from_datetime),
            ('resource_id', '=', False),
            ('leave_type', '=', 'public'),
            ('company_id', '=', self.company.id)
        ]
        global_leave_count = self.env['resource.calendar.leaves'].search_count(domain)
        return global_leave_count

    def is_weekend_check(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date = datetime.strptime(date_string, '%d-%m-%y').date()
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        initial_employment_date = employee.initial_employment_date
        end_date_of_contract = employee.end_date_of_contract
        if initial_employment_date and initial_employment_date > date:
            return False
        if end_date_of_contract and end_date_of_contract < date:
            return False
        # Fetch contract details for the employee
        contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
        # Check if the current date is a weekend based on the employee's contract
        if contract and contract.friday and date_obj.weekday() == 4:  # 4 represents Friday
            return True
        elif contract and contract.saturday and date_obj.weekday() == 5:  # 5 represents Saturday
            return True
        return False

    def is_weekend(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date = datetime.strptime(date_string, '%d-%m-%y').date()
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        initial_employment_date = employee.initial_employment_date
        end_date_of_contract = employee.end_date_of_contract
        if initial_employment_date and initial_employment_date > date:
            return False
        if end_date_of_contract and end_date_of_contract < date:
            return False
        if self.is_global_leave(date_string, employee_id):
            return False
        # Fetch contract details for the employee
        contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
        day_of_week = date_obj.strftime("%A")
        # Define weekend days based on contract
        weekend_days = {
            'Monday': contract.monday,
            'Tuesday': contract.tuesday,
            'Wednesday': contract.wednesday,
            'Thursday': contract.thursday,
            'Friday': contract.friday,
            'Saturday': contract.saturday,
            'Sunday': contract.sunday
        }
        # Check if the date falls within a special weekend period
        if employee.employee_weekend_eligible and self.is_special_weekend(date, day_of_week, employee):
            return True
        # If not eligible for special weekends, check regular weekends based on the contract
        if not employee.employee_weekend_eligible and weekend_days.get(day_of_week, False):
            return True
        # Check if the current date is a weekend based on the employee's contract
        # if contract and contract.friday and date_obj.weekday() == 4:  # 4 represents Friday
        #     return True
        # elif contract and contract.saturday and date_obj.weekday() == 5:  # 5 represents Saturday
        #     return True
        return False

    def is_special_weekend(self, date, day_of_week, employee):
        """
        Check if the given date falls within any special weekend period
        and if the day of the week is considered a weekend.
        """
        # special_weekends = employee.employee_weekend_ids.filtered(
        #     lambda d: d.date_from <= date <= d.date_to
        # )
        special_weekends = employee.employee_weekend_ids.filtered(
            lambda d: d.date_from and d.date_to and d.date_from <= date <= d.date_to
        )
        if special_weekends:
            # Check if the current day of the week is a weekend day for any special weekend record
            return any(
                getattr(special_weekend, day_of_week.lower(), False)
                for special_weekend in special_weekends
            )
        # If the date is before the first special weekend period, use the last special weekend configuration
        # last_special_weekend = employee.employee_weekend_ids.filtered(
        #     lambda d: d.date_to < date
        # ).sorted(key=lambda d: d.date_to, reverse=True)
        last_special_weekend = employee.employee_weekend_ids.filtered(
            lambda d: d.date_to and d.date_to < date
        ).sorted(key=lambda d: d.date_to, reverse=True)
        if last_special_weekend:
            last_record = last_special_weekend[0]
            return getattr(last_record, day_of_week.lower(), False)
        return False

    def is_global_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date = date_obj.date()
        previous_date = date - timedelta(days=1)
        next_date = date + timedelta(days=1)
        initial_employment_date = None
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        print("employee :", employee.name)
        end_date_of_contract = employee.end_date_of_contract
        if employee:
            initial_employment_date = employee.initial_employment_date
        if initial_employment_date and initial_employment_date > date:
            return False
        if end_date_of_contract and end_date_of_contract < date:
            return False
        date_from_datetime = datetime.combine(date_obj, datetime.min.time())
        date_to_datetime = datetime.combine(date_obj, datetime.max.time())
        print("date_to_datetime", date_to_datetime)
        work_location_company = employee.work_location_company
        # If no work location is set, default to self.company.id
        if not work_location_company:
            work_location_company = self.company
        domain = [
            ('date_from', '<=', date_to_datetime),
            ('date_to', '>=', date_from_datetime),
            ('resource_id', '=', False),
            ('leave_type', '=', 'public'),
            ('company_id', '=', work_location_company.id)
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        print("global_leave ", global_leave)
        # return bool(global_leave)
        if not global_leave:
            return False
        global_leave_start = min(leave.date_from for leave in global_leave).date()
        global_leave_end = max(leave.date_to for leave in global_leave).date()

        previous_day = global_leave_start - timedelta(days=1)
        next_day = global_leave_end + timedelta(days=1)

        # Find last working day before FH
        while self.is_weekend_check(previous_day.strftime('%d-%m-%y'), employee_id):
            previous_day -= timedelta(days=1)

        # Find next working day after FH
        while self.is_weekend_check(next_day.strftime('%d-%m-%y'), employee_id):
            next_day += timedelta(days=1)

        # Check attendance on those working days
        was_present_before = not self.is_absence(previous_day, employee_id)
        was_present_after = not self.is_absence(next_day, employee_id)

        if was_present_before or was_present_after:
            return True
        return False

        # Check if the days surrounding the global leave are weekends
        # if self.is_weekend_check(previous_date.strftime('%d-%m-%y'), employee_id) or self.is_weekend_check(
        #         next_date.strftime('%d-%m-%y'), employee_id):
        #     return True
        #
        # # Check absences for the working days just before and after the global leave
        # if not self.is_weekend_check(previous_date.strftime('%d-%m-%y'), employee_id) and not self.is_weekend_check(
        #         next_date.strftime('%d-%m-%y'), employee_id):
        #     if self.is_absence(previous_date, employee_id) and self.is_absence(next_date, employee_id):
        #         print("here gone")
        #         return False
        # return True

    def is_executive_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date = date_obj.date()
        initial_employment_date = None
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        end_date_of_contract = employee.end_date_of_contract
        if employee:
            initial_employment_date = employee.initial_employment_date
        if initial_employment_date and initial_employment_date > date:
            return False
        if end_date_of_contract and end_date_of_contract < date:
            return False
        date_from_datetime = datetime.combine(date_obj, datetime.min.time())
        date_to_datetime = datetime.combine(date_obj, datetime.max.time())
        work_location_company = employee.work_location_company
        # If no work location is set, default to self.company.id
        if not work_location_company:
            work_location_company = self.company
        domain = [
            ('date_from', '<=', date_to_datetime),
            ('date_to', '>=', date_from_datetime),
            ('resource_id', '=', False),
            ('leave_type', '=', 'executive'),
            ('company_id', '=', work_location_company.id)
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        # return bool(global_leave)
        if not global_leave:
            return False
        return True

    def is_absence(self, date, employee_id):
        date_from_datetime = datetime.combine(date, datetime.min.time())
        date_to_datetime = datetime.combine(date, datetime.max.time())
        attendance_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('check_in', '>=', date_from_datetime),
            ('check_in', '<=', date_to_datetime),
        ]
        attendance_record = self.env['hr.attendance'].search(attendance_domain)
        return not bool(attendance_record)

    def is_leave_total(self, employee_id):  # Add employee_id as an argument
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '!=', 'Short Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_casual_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Casual Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def casual_leave_count(self, employee_id):  # Add employee_id as an argument
        # date_obj = datetime.strptime(date_string, '%d-%m-%y').date()
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Casual Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_earn_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Earn Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def earn_leave_count(self, employee_id):  # Add employee_id as an argument
        # date_obj = datetime.strptime(date_string, '%d-%m-%y').date()
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Earn Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_lieu_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Lieu Leave')
        ])
        # return bool(leave_records)
        if leave_records:
            return 'half' if leave_records.request_unit_half else 'full'
        else:
            return None  # Or any other default value if no records are found

    def sick_leave_count(self, employee_id):  # Add employee_id as an argument
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Sick Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_sick_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Sick Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def lwp_leave_count(self, employee_id):
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Leave Without Pay')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_lwp_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Leave Without Pay')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def is_short_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Short Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def special_leave_count(self, employee_id):
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Special Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_special_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Special Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def get_department_priority(self, department_name, departments):
        matching_departments = departments.filtered(lambda dep: dep.name == department_name)
        if matching_departments:
            # Sort the matching departments based on department_priority
            sorted_departments = sorted(matching_departments, key=lambda dep: dep.department_priority, reverse=True)
            return sorted_departments[0].department_priority
        return float('inf')

    def short_leave_count(self, employee_id):
        """Count total short leave hours for the month"""
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Short Leave')
        ])
        total_short_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_short_leave_hours += leave_record.leave_hours
            else:
                total_short_leave_hours += leave_record.number_of_hours_display
        return total_short_leave_hours

