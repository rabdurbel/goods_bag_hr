from odoo import api, fields, models, _
import xlwt
from datetime import datetime, timezone, timedelta, date, time
import base64
from io import BytesIO
from collections import defaultdict


class MonthlyAttendanceDepartment(models.TransientModel):
    _name = 'monthly.attendance.department.wizard'
    _description = "Monthly Attendance report for department wise"

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True,)
    company = fields.Many2one('res.company', string="Company", required=True, default = lambda self: self.env.user.company_id.id, readonly=True)
    department = fields.Many2one('hr.department', required=True, string="Department", default = lambda self: self.env.user.employee_ids and self.env.user.employee_ids[0].department_id.id or False, readonly=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    # def monthly_department_attendance_generate(self):
    #     self.ensure_one()
    #     attendance_wizard = self.env['monthly.employee.attendance.wizard'].create({
    #         'date_from': self.date_from,
    #         'date_to': self.date_to,
    #         'company': self.company.id,
    #     })
    #     # Call the method and pass the department
    #     action = attendance_wizard.monthly_all_employee_attendance_generate(department=self.department)
    #     if attendance_wizard.excel_file:
    #         self.excel_file = attendance_wizard.excel_file
    #         self.file_name = attendance_wizard.file_name
    #     else:
    #         print("No Excel file generated in the attendance wizard.")
    #         # Optionally, you could return the action to open the form if needed
    #     return action

    def monthly_all_employee_attendance_generate(self):
        # Get all employee data from hr.employee model
        function = self.env['monthly.employee.attendance.wizard']
        total_days = function.calculate_total_days(self.date_from, self.date_to)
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
        # employees_attendance = {}
        leave_domain = [
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to)
        ]
        if self.department:
            leave_domain.append(('employee_id.department_id', '=', self.department.id))
        leave_records = self.env['hr.leave'].sudo().search(leave_domain)
        # local_tz = pytz.timezone('Asia/Dhaka')
        for rec in atten:
            employee_id = rec.employee_id.employee_id_serial
            join_date = rec.employee_id.initial_employment_date
            name = rec.employee_id.name
            designation = rec.employee_id.job_title
            department = rec.employee_id.department_id.name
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
        ########
        for leave in leave_records:
            if leave.state == 'validate':
                employee_id = leave.employee_id.employee_id_serial
                # employeeid = leave.employee_id.id
                leave_type = leave.holiday_status_id.name
                # leave_quantity = leave.number_of_days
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
        #######
        # ---------- department and designation priority sorting -------------------
        result = sorted(list(employees_attendance.values()), key=lambda x: (
            function.get_department_priority(x['department'], departments),
            function.get_job_designation_priority(x['designation'], x['department'])
        ))

        print("employees_attendance", employees_attendance)
        workbook = xlwt.Workbook(encoding='utf-8')
        worksheet = workbook.add_sheet('Monthly All Employee Attendance Report')
        # attendance_dates = sorted(set([att_date for emp_att in result for att_date in emp_att['check_in']]))
        date_range_list = [self.date_from + timedelta(days=i) for i in range((self.date_to - self.date_from).days + 1)]
        attendance_dates = [date.strftime('%d-%m-%y') for date in date_range_list]
        attendance_day = [date.strftime('%d') for date in date_range_list]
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
        # state = active_company.state_id.name
        country = active_company.country_id.name
        # Build the company address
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
        new_column_index = 3 + len(attendance_dates)  # column for late days
        worksheet.col(new_column_index).width = 800  # column for late days
        late_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on; ')
        late_format.font.height = 0x090
        new_column_index = 4 + len(attendance_dates)  # column for WH
        worksheet.col(new_column_index).width = 950  # column for WH
        new_column_index = 5 + len(attendance_dates)  # column for FH
        worksheet.col(new_column_index).width = 900  # column for FH
        new_column_index = 6 + len(attendance_dates)  # column for CL
        worksheet.col(new_column_index).width = 900  # column for CL
        new_column_index = 7 + len(attendance_dates)  # column for SL
        worksheet.col(new_column_index).width = 900  # column for SL
        new_column_index = 8 + len(attendance_dates)  # column for LWP
        worksheet.col(new_column_index).width = 900  # column for LWP
        new_column_index = 9 + len(attendance_dates)  # column for lieu
        worksheet.col(new_column_index).width = 900  # column for lieu
        new_column_index = 10 + len(attendance_dates)  # column for total leave
        worksheet.col(new_column_index).width = 900  # column for total leave
        new_column_index = 11 + len(attendance_dates)  # column for absent
        worksheet.col(new_column_index).width = 900  # column for absent
        new_column_index = 12 + len(attendance_dates)  # column for twd
        worksheet.col(new_column_index).width = 900  # column for twd
        new_column_index = 13 + len(attendance_dates)  # column for payable days
        worksheet.col(new_column_index).width = 900  # column for payable days
        leave_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on;')
        leave_format.font.height = 0x090
        date_style = xlwt.easyxf(num_format_str='dd-mm-yyyy')
        # Adjust row numbers for headers and data
        header_row = 3
        data_start_row = 4
        worksheet.write(header_row, 0, 'ID', header_style)
        worksheet.write(header_row, 1, 'Name', header_style)
        worksheet.write(header_row, 2, 'Designation', header_style)
        ##########
        num_leave_columns = 3
        num_columns += num_leave_columns
        worksheet.write(header_row, 3 + len(attendance_dates), 'Late Days', late_format)  # New column
        # as per text length row height will be increase
        row_height = 1100
        worksheet.row(header_row).height_mismatch = True
        worksheet.row(header_row).height = row_height
        worksheet.write(header_row, 4 + len(attendance_dates), 'WH', header_style)  # New column
        worksheet.write(header_row, 5 + len(attendance_dates), 'FH', header_style)  # New column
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
        #################
        # Set a fixed width for the columns starting from column index 3 (adjust as needed).
        fixed_column_width = 1000  # Adjust the width as needed.
        for i in range(3, 3 + len(attendance_dates)):
            worksheet.col(i).width = fixed_column_width
        for i, attendance_date in enumerate(attendance_dates):
            # day_of_month = datetime.strptime(attendance_date, '%d-%m-%y').strftime('%d')
            day_of_month = date_range_list[i].day
            worksheet.write(header_row, i + 3, day_of_month, header_style)
        row = data_start_row
        # ----
        # departments mapping if multi-company activated it will use selected company
        department_mapping = {}
        for department in departments:
            department_mapping[department.name] = department

        department_groups = {}
        for employee_attendance in result:
            department = employee_attendance['department']
            if department not in department_groups:
                department_groups[department] = []
            department_groups[department].append(employee_attendance)
        for department, employees in department_groups.items():
            department_record = department_mapping.get(department)
            if department_record:
                department_priority = department_record.department_priority
            else:
                department_priority = float('inf')
            worksheet.write_merge(row, row, 0, num_columns - 1, department, department_style)
            row += 1
            # ----------designation priority sorting -------------------
            employees = sorted(employees, key=lambda x: (
                department_priority if department_priority != float('inf') else x['department'],
                function.get_job_designation_priority(x['designation'], x['department'])
            ))

            for employee_attendance in employees:
                print(" employee_attendance  ;", employee_attendance)
                total_absent = 0
                total_working_day = 0
                total_lieu = 0
                total_cl = 0
                total_sl = 0
                total_lwp = 0
                total_short_leave = 0
                total_spl_leave = 0
                total_earn_leave = 0
                total_public_holiday = 0
                employee_id = employee_attendance['employeeId']
                employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
                if employee:
                    contract = employee.contract_id
                    if contract:
                        resource_calendar = contract.resource_calendar_id
                        if resource_calendar:
                            hours_per_day = resource_calendar.hours_per_day
                            print("Hours per day:+++++++++++++++++++++++++++++++++++++++++++++++++++++++",
                                  hours_per_day)
                            # Now you can use 'hours_per_day' as needed in your calculations.
                        else:
                            print("Employee has no associated resource calendar.")
                    else:
                        print("Employee has no associated contract.")
                else:
                    print("Employee not found.")
                name = employee_attendance['name']
                print("employee name", name)
                designation = employee_attendance['designation']
                department = employee_attendance['department']
                department_record = department_mapping.get(department)
                if department_record:
                    department_priority = department_record.department_priority
                else:
                    department_priority = float('inf')
                join_date = employee_attendance['join_date']
                attendance_records = employee_attendance['check_in']
                attendance_records_check_out = employee_attendance['check_out']

                ###########
                late_days = employee_attendance.get('late', 0)  # Get the total late days count
                deduct_weekend = function.count_deductible_weekends(employee_id, self.date_from, self.date_to)
                print("deduct_weekend+++++++++++++++++++++++++ ", deduct_weekend)
                weekend = function.count_weekends(employee_id, self.date_from, self.date_to)
                print("weekend---------------------------------", weekend)
                weekend_total = weekend - deduct_weekend
                public_holiday = function.get_global_leave_count(self.date_from, self.date_to)
                print("public holiday ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++, ", public_holiday)
                ###########
                worksheet.write(row, 0, employee_id, centered_style)
                worksheet.write(row, 1, name, name_style)
                # as per text length row height will be increase
                text_length = len(name)
                row_height = 300 * (text_length // 30)
                worksheet.row(row).height_mismatch = True
                worksheet.row(row).height = row_height
                worksheet.write(row, 2, designation, designation_style)
                # as per text length row height will be increase
                if not designation:
                    text_length = 6
                else:
                    # Calculate the length when 'designation' is True
                    text_length = len(designation)
                # text_length = len(designation)
                row_height = 300 * (text_length // 30)
                worksheet.row(row).height_mismatch = True
                worksheet.row(row).height = row_height
                ########
                attendance_daywise_status = []
                for i, report_attendance_date in enumerate(attendance_dates):
                    col = i + 3
                    day_status = ""
                    if function.is_executive_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'EOL', centered_style)
                        total_public_holiday += 1
                        day_status = "EOL"
                    elif function.is_global_leave(report_attendance_date, employee_id):  # Check for global leave
                        worksheet.write(row, col, 'FH', centered_style)
                        total_public_holiday += 1
                        day_status = "FH"
                    elif function.is_casual_leave(report_attendance_date, employee_id):  # Provide the employee_id
                        worksheet.write(row, col, 'CL', centered_style)
                        cl_leave = function.casual_leave_count(employee_id)
                        total_cl = cl_leave
                        cl_hour = function.is_casual_leave(report_attendance_date, employee_id)
                        day_status = "CL"
                        if cl_hour < 9:
                            total_working_day += 1
                    elif function.is_lieu_leave(report_attendance_date, employee_id):  # Provide the employee_id
                        # worksheet.write(row, col, 'LL', centered_style)
                        # total_lieu += 1
                        lieu_leave_type = function.is_lieu_leave(report_attendance_date, employee_id)
                        if lieu_leave_type == 'half':
                            worksheet.write(row, col, 'LL(H)', centered_style)
                            day_status = "LL(H)"
                            total_working_day += 1
                        elif lieu_leave_type == 'full':
                            worksheet.write(row, col, 'LL', centered_style)
                            day_status = "LL"
                            total_lieu += 1
                    elif function.is_sick_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'ML', centered_style)
                        sl_leave = function.sick_leave_count(employee_id)
                        sl_hour = function.is_sick_leave(report_attendance_date, employee_id)
                        total_sl = sl_leave
                        day_status = "ML"
                        if sl_hour < 9:
                            total_working_day += 1
                    elif function.is_lwp_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'LWP', centered_style)
                        lwp_leave_count = function.lwp_leave_count(employee_id)
                        lwp_leave = function.is_lwp_leave(report_attendance_date, employee_id)
                        total_lwp = lwp_leave_count
                        day_status = "LWP"
                        if lwp_leave < 9:
                            total_working_day += 1
                    elif function.is_short_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'SL', centered_style)
                        short_leave = function.is_short_leave(report_attendance_date, employee_id)
                        total_short_leave += short_leave
                        day_status = "SL"
                        if short_leave < 9:
                            total_working_day += 1
                    elif function.is_special_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'SPL', centered_style)
                        spl_leave = function.special_leave_count(employee_id)
                        total_spl_leave = spl_leave
                        spl_hour = function.is_special_leave(report_attendance_date, employee_id)
                        day_status = "SPL"
                        if spl_hour < 9:
                            total_working_day += 1
                    elif function.is_earn_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'EL', centered_style)
                        earn_leave = function.earn_leave_count(employee_id)
                        total_earn_leave = earn_leave
                        earn_hour = function.is_earn_leave(report_attendance_date, employee_id)
                        day_status = "EL"
                        if earn_hour < 9:
                            total_working_day += 1
                    elif function.is_weekend(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'WH', centered_style)
                        day_status = "WH"
                    elif report_attendance_date in attendance_records:
                        status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status', False)
                        attendance_record = attendance_records.get(report_attendance_date, {})
                        check_in_times = attendance_record.get('check_in_datetime', [])
                        # check_out_times = attendance_records_check_out.get(report_attendance_date, [])
                        check_out_times = [time for time in attendance_records_check_out.get(report_attendance_date, []) if time is not None]
                        check_in_time = min(check_in_times) if check_in_times else None
                        check_out_time = max(check_out_times) if check_out_times else None

                        def time_diff_in_hours(start_time, end_time):
                            """Calculate the difference between two times in hours."""
                            start_time = datetime.strptime(start_time, "%H:%M:%S").time()
                            end_time = datetime.strptime(end_time, "%H:%M:%S").time()
                            start_seconds = start_time.hour * 3600 + start_time.minute * 60 + start_time.second
                            end_seconds = end_time.hour * 3600 + end_time.minute * 60 + end_time.second
                            diff_seconds = end_seconds - start_seconds
                            if diff_seconds < 0:  # Handle overnight shifts
                                diff_seconds += 24 * 3600
                            return diff_seconds / 3600

                        def format_time(time_str):
                                # Ensure time string is in HH:MM:SS format
                                if time_str:
                                    return time_str.zfill(8)  # Pad with leading zeros if needed
                                return "00:00:00"
                        if employee.employee_shift:
                            shift_end_time = function.get_shift_end_time(employee.id, report_attendance_date)
                            shift_end_time = str(shift_end_time)
                            shift_end_time = format_time(shift_end_time)
                        else:
                            shift_end_time = format_time("17:00")

                        if status == 'travel':
                            worksheet.write(row, col, 'T', centered_style)
                            day_status = "T"
                            total_working_day += 1
                        elif check_in_time and check_out_time:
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
                worksheet.write(row, 3 + len(attendance_dates), late_days, centered_style)
                worksheet.write(row, 4 + len(attendance_dates), weekend_total, centered_style)
                worksheet.write(row, 5 + len(attendance_dates), total_public_holiday, centered_style)
                worksheet.write(row, 6 + len(attendance_dates), total_cl, centered_style)
                worksheet.write(row, 7 + len(attendance_dates), total_sl, centered_style)
                worksheet.write(row, 8 + len(attendance_dates), total_lwp, centered_style)
                worksheet.write(row, 9 + len(attendance_dates), total_lieu, centered_style)
                worksheet.write(row, 10 + len(attendance_dates), total_spl_leave, centered_style)
                worksheet.write(row, 11 + len(attendance_dates), total_earn_leave, centered_style)
                total_cl_days = total_cl / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_lwp_days = total_lwp / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_sl_days = total_sl / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_lieu_days = total_lieu  # here hours_per_day is this employee Working Schedule hours
                total_spl_leave_days = total_spl_leave / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_earn_leave_days = total_earn_leave / hours_per_day
                total_short_leave_days = total_short_leave / hours_per_day
                total_leave = total_cl_days + total_sl_days + total_lieu_days + total_spl_leave_days + total_earn_leave_days
                total_leave = "{:.2f}".format(total_leave)
                # a = self.is_leave_total(employee_id)
                worksheet.write(row, 12 + len(attendance_dates), total_leave, centered_style)
                worksheet.write(row, 13 + len(attendance_dates), total_absent, centered_style)
                worksheet.write(row, 14 + len(attendance_dates), total_working_day, centered_style)
                payable_days = total_working_day + weekend_total + total_public_holiday + total_cl_days + int(
                    total_sl_days) + total_lieu_days + total_spl_leave_days + int(total_earn_leave_days)
                initial_payable = total_days - total_absent - total_lwp_days
                if payable_days > total_days:
                    payable_days = total_days
                if initial_payable < payable_days:
                    payable_days = initial_payable
                if late_days >= 3:
                    deduct = late_days // 3
                    payable_days = payable_days - deduct
                worksheet.write(row, 15 + len(attendance_dates), int(payable_days), centered_style)
                row += 1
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
            'res_model': 'monthly.attendance.department.wizard',
            'target': 'new',
            'res_id': self.id,
        }