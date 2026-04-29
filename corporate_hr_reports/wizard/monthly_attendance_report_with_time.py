from odoo import api, fields, models, _
import xlwt
from datetime import datetime, timezone, timedelta
import base64
from io import BytesIO
import pytz


class MonthlyAllEmployeeAttendanceTimeShow(models.TransientModel):
    _name = 'monthly.employee.attendance.time.wizard'

    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    company = fields.Many2one('res.company', string="Company", required=True)
    department = fields.Many2one('hr.department', string="Department")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def monthly_all_employee_attendance_with_time_generate(self):
        # ==== Get all employee data from hr.employee model  start =====
        employee_domain = [
            ('company_id', '=', self.company.id), ('contract_ids.state', '=', 'open'),
        ]
        if self.department:
            employee_domain.append(('department_id', '=', self.department.id))
        employees = self.env['hr.employee'].search(employee_domain)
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
                'late': 0,
            }
        # ==== Get all employee data from hr.employee model  end =====
        domain = [
            ('check_in', '>=', self.date_from),
            ('check_in', '<=', self.date_to),
            ('employee_id.company_id', '=', self.company.id)
        ]
        if self.department:
            domain.append(('employee_id.department_id', '=', self.department.id))
        atten = self.env['hr.attendance'].search(domain)
        checkout_records = self.get_checkout_records()
        # Only consider departments that belong to the selected company
        department_domain = [('company_id', '=', self.company.id)]
        departments = self.env['hr.department'].search(department_domain)
        # employees_attendance = {}
        leave_domain = [
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to)
        ]
        if self.department:
            leave_domain.append(('employee_id.department_id', '=', self.department.id))
        leave_records = self.env['hr.leave'].search(leave_domain)
        print("leave_records", leave_records)
        # local_tz = pytz.timezone('Asia/Dhaka')
        for rec in atten:
            employee_id = rec.employee_id.employee_id_serial
            join_date = rec.employee_id.initial_employment_date
            name = rec.employee_id.name
            designation = rec.employee_id.job_title
            department = rec.employee_id.department_id.name
            # check_in_localized = rec.check_in.replace(tzinfo=timezone.utc).astimezone(local_tz)
            check_in_localized = rec.check_in
            check_in_datetime = check_in_localized.strftime('%H:%M')
            check_in_date = check_in_localized.strftime('%d-%m-%y')
            late = rec.late_check_in
            if employee_id in employees_attendance:
                if check_in_date not in employees_attendance[employee_id]['check_in']:
                    employees_attendance[employee_id]['check_in'][check_in_date] = [check_in_datetime]
                else:
                    employees_attendance[employee_id]['check_in'][check_in_date].append(check_in_datetime)
                employees_attendance[employee_id]['late'] += 1 if late else 0  # Count late days
            # else:
            #     employees_attendance[employee_id] = {
            #         'employeeId': employee_id,
            #         'name': name,
            #         'designation': designation,
            #         'department': department,
            #         'check_in': {check_in_date: [check_in_datetime]},
            #         'join_date': join_date,
            #         "late": 1 if late else 0
            #     }
        ########
        for leave in leave_records:
            if leave.state == 'validate':
                employee_id = leave.employee_id.employee_id_serial
                # employeeid = leave.employee_id.id
                leave_type = leave.holiday_status_id.name
                leave_quantity = leave.number_of_days
                print("leave_quantity", leave_quantity)
                if employee_id in employees_attendance:
                    if 'leaves' not in employees_attendance[employee_id]:
                        employees_attendance[employee_id]['leaves'] = {
                            'casual_leave': 0,
                            'sick_leave': 0,
                            'lwp': 0,
                            'total_leave': 0
                        }
                    if leave_type == 'Casual Leave':
                        employees_attendance[employee_id]['leaves']['casual_leave'] += leave_quantity
                    elif leave_type == 'Sick Leave':
                        employees_attendance[employee_id]['leaves']['sick_leave'] += leave_quantity
                    elif leave_type == 'Leave Without Pay':
                        employees_attendance[employee_id]['leaves']['lwp'] += leave_quantity
                    employees_attendance[employee_id]['leaves']['total_leave'] += leave_quantity
                else:
                    print(f"Employee {employee_id} not found in attendance data.")
        #######
        # department show without priority wise
        # result = sorted(list(employees_attendance.values()),
        #                 key=lambda x: str(x['department']) if isinstance(x['department'], bool) else x['department'])
        # ===========department show priority wise =====================
        # result = sorted(list(employees_attendance.values()), key=lambda x: (
        #     self.env['hr.department'].search([('name', '=', x['department'])]).department_priority if x[
        #         'department'] else float('inf'),
        #     x['department']
        # ))
        result = sorted(list(employees_attendance.values()), key=lambda x: (
            self.get_department_priority(x['department'], departments),
            self.get_job_designation_priority(x['designation'])
        ))

        print(employees_attendance)
        workbook = xlwt.Workbook(encoding='utf-8')
        worksheet = workbook.add_sheet('Monthly All Employee Attendance Report')
        # attendance_dates = sorted(set([att_date for emp_att in result for att_date in emp_att['check_in']]))
        date_range_list = [self.date_from + timedelta(days=i) for i in range((self.date_to - self.date_from).days + 1)]
        attendance_dates = [date.strftime('%d-%m-%y') for date in date_range_list]

        # Add report title, address and date range
        title_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
        department_style = xlwt.easyxf('font: bold on; align: vert center, horiz left')
        num_columns = 5 + len(attendance_dates) - 1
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
        month_name = self.date_from.strftime('%B %Y')
        date_range = f"{self.date_from.strftime('%d-%m-%Y')} to {self.date_to.strftime('%d-%m-%Y')} \t ({month_name}) \n Monthly Attendance Report "
        worksheet.write_merge(2, 2, 0, num_columns, date_range, title_style)
        date_range_row_height = 600
        worksheet.row(2).height_mismatch = True
        worksheet.row(2).height = date_range_row_height
        header_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
        centered_style = xlwt.easyxf('align:vertical center, horizontal center')
        date_style = xlwt.easyxf(num_format_str='dd-mm-yyyy')
        # Adjust row numbers for headers and data
        header_row = 3
        data_start_row = 4
        worksheet.write(header_row, 0, 'ID', header_style)
        worksheet.write(header_row, 1, 'Name', header_style)
        worksheet.write(header_row, 2, 'Designation', header_style)
        worksheet.write(header_row, 3, 'Department', header_style)
        worksheet.write(header_row, 4, 'Join Date', header_style)
        ##########
        num_leave_columns = 3
        num_columns += num_leave_columns
        worksheet.write(header_row, 5 + len(attendance_dates), 'Late Days', header_style)  # New column
        worksheet.write(header_row, 6 + len(attendance_dates), 'WH', header_style)  # New column
        worksheet.write(header_row, 7 + len(attendance_dates), 'FH', header_style)  # New column
        worksheet.write(header_row, 8 + len(attendance_dates), 'CL', header_style)
        worksheet.write(header_row, 9 + len(attendance_dates), 'SL', header_style)
        worksheet.write(header_row, 10 + len(attendance_dates), 'LWP', header_style)
        worksheet.write(header_row, 11 + len(attendance_dates), 'Total Leave', header_style)
        worksheet.write(header_row, 12 + len(attendance_dates), 'Absent', header_style)
        worksheet.write(header_row, 13 + len(attendance_dates), 'TWD', header_style)
        worksheet.write(header_row, 14 + len(attendance_dates), 'Payable Days', header_style)
        #################
        for i, attendance_date in enumerate(attendance_dates):
            # day_of_month = datetime.strptime(attendance_date, '%d-%m-%y').strftime('%d')
            day_of_month = date_range_list[i].day
            worksheet.write(header_row, i + 5, day_of_month, header_style)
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
            # ----
            # ============ employee show designation priority wise =============
            # employees = sorted(employees, key=lambda x: (
            #     self.env['hr.department'].search([('name', '=', x['department'])]).department_priority if x[
            #         'department'] else float('inf'),
            #     self.get_job_designation_priority(x['designation'])
            # ))
            employees = sorted(employees, key=lambda x: (
                department_priority if department_priority != float('inf') else x['department'],
                self.get_job_designation_priority(x['designation'])
            ))
            for employee_attendance in employees:
                total_absent = 0
                total_working_day = 0
                employee_id = employee_attendance['employeeId']
                name = employee_attendance['name']
                designation = employee_attendance['designation']
                department = employee_attendance['department']
                department_record = department_mapping.get(department)
                if department_record:
                    department_priority = department_record.department_priority
                else:
                    department_priority = float('inf')
                join_date = employee_attendance['join_date']
                attendance_records = employee_attendance['check_in']
                ###########
                late_days = employee_attendance.get('late', 0)  # Get the total late days count
                weekend_total = self.count_fridays(self.date_from, self.date_to)
                public_holiday = self.get_global_leave_count(self.date_from, self.date_to)
                print("public_holiday", public_holiday)
                casual_leave = employee_attendance.get('leaves', {}).get('casual_leave', 0)
                print("casual_leave", casual_leave)
                sick_leave = employee_attendance.get('leaves', {}).get('sick_leave', 0)
                print("sick_leave", sick_leave)
                lwp = employee_attendance.get('leaves', {}).get('lwp', 0)
                total_leave = employee_attendance.get('leaves', {}).get('total_leave', 0)
                ###########
                worksheet.write(row, 0, employee_id, centered_style)
                worksheet.write(row, 1, name, centered_style)
                worksheet.write(row, 2, designation, centered_style)
                worksheet.write(row, 3, department, centered_style)
                worksheet.write(row, 4, join_date.strftime('%d-%m-%Y') if join_date else None, date_style)
                ##########
                worksheet.write(row, 5 + len(attendance_dates), late_days, centered_style)
                worksheet.write(row, 6 + len(attendance_dates), weekend_total, centered_style)
                worksheet.write(row, 7 + len(attendance_dates), public_holiday, centered_style)
                worksheet.write(row, 8 + len(attendance_dates), casual_leave, centered_style)
                worksheet.write(row, 9 + len(attendance_dates), sick_leave, centered_style)
                worksheet.write(row, 10 + len(attendance_dates), lwp, centered_style)
                worksheet.write(row, 11 + len(attendance_dates), total_leave, centered_style)
                ########
                for i, report_attendance_date in enumerate(attendance_dates):
                    print("report_attendance_date", report_attendance_date)
                    col = i + 5
                    if report_attendance_date in attendance_records:
                        check_in_times = attendance_records[report_attendance_date]
                        check_out_times = checkout_records.get(employee_id, {}).get(report_attendance_date, [])
                        if check_in_times or check_out_times:
                            times_str = '\n'.join([f'I: {check_in}\n O: {check_out}' for check_in, check_out in
                                                   zip(check_in_times, check_out_times)])
                            worksheet.write(row, col, times_str, centered_style)
                            cell_height = 500
                            worksheet.row(row).height_mismatch = True
                            worksheet.row(row).height = cell_height
                        else:
                            worksheet.write(row, col, '', centered_style)
                        # check_in_times = attendance_records[report_attendance_date]
                        # times_str = '\n'.join(check_in_times)
                        # worksheet.write(row, col, times_str, centered_style)
                        total_working_day += 1
                    elif self.is_weekend(report_attendance_date):
                        worksheet.write(row, col, 'WH', centered_style)
                    elif self.is_global_leave(report_attendance_date):  # Check for global leave
                        worksheet.write(row, col, 'FH', centered_style)
                    elif self.is_casual_leave(report_attendance_date, employee_id):  # Provide the employee_id
                        worksheet.write(row, col, 'CL', centered_style)
                    elif self.is_sick_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'SL', centered_style)
                    else:
                        worksheet.write(row, col, "A", centered_style)
                        total_absent += 1
                worksheet.write(row, 12 + len(attendance_dates), total_absent, centered_style)
                worksheet.write(row, 13 + len(attendance_dates), total_working_day, centered_style)
                payable_days = total_working_day + weekend_total + public_holiday + casual_leave + sick_leave
                worksheet.write(row, 14 + len(attendance_dates), payable_days, centered_style)
                row += 1
        output = BytesIO()
        workbook.save(output)
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'monthly_all_employee_attendance_report_with_time.xls'
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'monthly.employee.attendance.time.wizard',
            'target': 'new',
            'res_id': self.id
        }

    def get_checkout_records(self):
        # Initialize an empty dictionary to store checkout records
        checkout_records = {}

        checkout_domain = [
            ('check_out', '>=', self.date_from),
            ('check_out', '<=', self.date_to),
            ('employee_id.company_id', '=', self.company.id)
        ]
        if self.department:
            checkout_domain.append(('employee_id.department_id', '=', self.department.id))
        checkout_atten = self.env['hr.attendance'].search(checkout_domain)
        # local_tz = pytz.timezone('Asia/Dhaka')
        for rec in checkout_atten:
            # check_out_localized = rec.check_out.replace(tzinfo=pytz.utc).astimezone(local_tz)
            check_out_localized = rec.check_out
            check_out_datetime = check_out_localized.strftime('%H:%M')
            check_out_date = check_out_localized.strftime('%d-%m-%y')
            employee_id = rec.employee_id.employee_id_serial

            if employee_id in checkout_records:
                if check_out_date not in checkout_records[employee_id]:
                    checkout_records[employee_id][check_out_date] = [check_out_datetime]
                else:
                    checkout_records[employee_id][check_out_date].append(check_out_datetime)
            else:
                checkout_records[employee_id] = {check_out_date: [check_out_datetime]}
        print("checkout_records", checkout_records)
        return checkout_records

    def get_job_designation_priority(self, job_name):
        matching_jobs = self.env['hr.job'].search([('name', '=', job_name)])

        if matching_jobs:
            # Sort the matching jobs based on designation_priority
            sorted_jobs = sorted(matching_jobs, key=lambda job: job.designation_priority, reverse=True)
            return sorted_jobs[0].designation_priority

        return float('inf')

    def count_fridays(self, date_from, date_to):
        count = 0
        current_date = date_from
        while current_date <= date_to:
            if current_date.weekday() == 4:  # Friday corresponds to weekday index 4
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
            ('company_id', '=', self.company.id)
        ]
        global_leave_count = self.env['resource.calendar.leaves'].search_count(domain)
        return global_leave_count

    def is_weekend(self, date_string):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        return date_obj.weekday() == 4

    def is_global_leave(self, date_string):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date_from_datetime = datetime.combine(date_obj, datetime.min.time())
        date_to_datetime = datetime.combine(date_obj, datetime.max.time())

        domain = [
            ('date_from', '<=', date_to_datetime),
            ('date_to', '>=', date_from_datetime),
            ('resource_id', '=', False),
            ('company_id', '=', self.company.id)
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        return bool(global_leave)

    def is_casual_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('holiday_status_id.name', '=', 'Casual Leave')
        ])
        return bool(leave_records)

    def is_sick_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('holiday_status_id.name', '=', 'Sick Leave')
        ])
        return bool(leave_records)

    def get_department_priority(self, department_name, departments):
        matching_departments = departments.filtered(lambda dep: dep.name == department_name)
        if matching_departments:
            # Sort the matching departments based on department_priority
            sorted_departments = sorted(matching_departments, key=lambda dep: dep.department_priority, reverse=True)
            return sorted_departments[0].department_priority
        return float('inf')

