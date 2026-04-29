from odoo import api, fields, models, _
from collections import defaultdict
import xlwt
from xlwt import Borders, Pattern, Alignment
from datetime import datetime, timezone
import base64
from io import BytesIO
import pytz


class LateShow(models.TransientModel):
    _name = 'attendance.report'

    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    company = fields.Many2one('res.company', string="Company")
    department = fields.Many2one('hr.department', string="Department")
    late = fields.Boolean(default=False, string="Only Late")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    # def attendance_report_generate(self):
    #     atten = self.env['hr.attendance'].search([
    #         ('check_in', '>=', self.date_from),
    #         ('check_in', '<=', self.date_to)
    #     ])
    #     employees_attendance = {}
    #     for rec in atten:
    #         employee_id = rec.employee_id.id
    #         join_date = rec.employee_id.initial_employment_date
    #         name = rec.employee_id.name
    #         designation = rec.employee_id.job_title
    #         department = rec.employee_id.department_id.name
    #         check_in_datetime = rec.check_in.strftime('%Y-%m-%d %H:%M:%S')
    #         check_in_date = rec.check_in.strftime('%Y-%m-%d')
    #
    #         if employee_id in employees_attendance:
    #             if check_in_date not in employees_attendance[employee_id]['check_in']:
    #                 employees_attendance[employee_id]['check_in'][check_in_date] = [check_in_datetime]
    #             else:
    #                 employees_attendance[employee_id]['check_in'][check_in_date].append(check_in_datetime)
    #         else:
    #             employees_attendance[employee_id] = {
    #                 'employeeId': employee_id,
    #                 'name': name,
    #                 'designation': designation,
    #                 'department': department,
    #                 'check_in': {check_in_date: [check_in_datetime]},
    #                 'join_date': join_date,
    #             }
    #
    #     result = list(employees_attendance.values())
    #     workbook = xlwt.Workbook(encoding='utf-8')
    #     worksheet = workbook.add_sheet('Attendance Report')
    #
    #     header_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
    #     date_style = xlwt.easyxf(num_format_str='yyyy-mm-dd')
    #     datetime_style = xlwt.easyxf(num_format_str='yyyy-mm-dd hh:mm:ss')
    #
    #     worksheet.write(0, 0, 'Employee ID', header_style)
    #     worksheet.write(0, 1, 'Name', header_style)
    #     worksheet.write(0, 2, 'Designation', header_style)
    #     worksheet.write(0, 3, 'Department', header_style)
    #     worksheet.write(0, 4, 'Join Date', header_style)
    #
    #     attendance_dates = sorted(set([att_date for emp_att in result for att_date in emp_att['check_in']]))
    #
    #     for i, attendance_date in enumerate(attendance_dates):
    #         worksheet.write(0, i + 5, attendance_date, header_style)
    #
    #     row = 1
    #     for employee_attendance in result:
    #         employee_id = employee_attendance['employeeId']
    #         name = employee_attendance['name']
    #         designation = employee_attendance['designation']
    #         department = employee_attendance['department']
    #         join_date = employee_attendance['join_date']
    #         attendance_records = employee_attendance['check_in']
    #
    #         worksheet.write(row, 0, employee_id)
    #         worksheet.write(row, 1, name)
    #         worksheet.write(row, 2, designation)
    #         worksheet.write(row, 3, department)
    #         worksheet.write(row, 4, join_date.strftime('%Y-%m-%d'), date_style)
    #
    #         for i, report_attendance_date in enumerate(attendance_dates):
    #             col = i + 5
    #             if report_attendance_date in attendance_records:
    #                 check_in_datetimes = ", ".join(attendance_records[report_attendance_date])
    #                 worksheet.write(row, col, check_in_datetimes)
    #             else:
    #                 worksheet.write(row, col, "", date_style)
    #
    #         row += 1
    #
    #     output = BytesIO()
    #     workbook.save(output)
    #     report_data = output.getvalue()
    #     output.close()
    #     excel_file = base64.b64encode(report_data)
    #     self.excel_file = excel_file
    #     self.file_name = 'attendance_report.xlsx'
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'attendance.report',
    #         'target': 'new',
    #         'res_id': self.id
    #     }

    def attendance_report_generate(self):
        atten = self.env['hr.attendance'].search([
            ('check_in', '>=', self.date_from),
            ('check_in', '<=', self.date_to),
            ('employee_id.company_id', '=', self.company.id)
        ])
        employees_attendance = {}
        leave_records = self.env['hr.leave'].search([
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to)
        ])

        local_tz = pytz.timezone('Asia/Dhaka')

        for rec in atten:
            employee_id = rec.employee_id.id
            join_date = rec.employee_id.initial_employment_date
            name = rec.employee_id.name
            designation = rec.employee_id.job_title
            department = rec.employee_id.department_id.name
            check_in_localized = rec.check_in.replace(tzinfo=timezone.utc).astimezone(local_tz)
            check_in_datetime = check_in_localized.strftime('%Y-%m-%d %H:%M:%S')
            check_in_date = check_in_localized.strftime('%Y-%m-%d')

            if employee_id in employees_attendance:
                if check_in_date not in employees_attendance[employee_id]['check_in']:
                    employees_attendance[employee_id]['check_in'][check_in_date] = [check_in_datetime]
                else:
                    employees_attendance[employee_id]['check_in'][check_in_date].append(check_in_datetime)

            else:
                employees_attendance[employee_id] = {
                    'employeeId': employee_id,
                    'name': name,
                    'designation': designation,
                    'department': department,
                    'check_in': {check_in_date: [check_in_datetime]},
                    'join_date': join_date,
                }

        ########
        for leave in leave_records:
            employee_id = leave.employee_id.id
            leave_type = leave.holiday_status_id.name

            if employee_id in employees_attendance:
                if 'leaves' not in employees_attendance[employee_id]:
                    employees_attendance[employee_id]['leaves'] = {
                        'casual_leave': 0,
                        'sick_leave': 0,
                        'lwp': 0,
                        'total_leave': 0
                    }
                employees_attendance[employee_id]['leaves']['total_leave'] += 1

                if leave_type == 'Casual Leave':
                    employees_attendance[employee_id]['leaves']['casual_leave'] += 1
                elif leave_type == 'Sick Leave':
                    employees_attendance[employee_id]['leaves']['sick_leave'] += 1
                elif leave_type == 'LWP':
                    employees_attendance[employee_id]['leaves']['lwp'] += 1
        #######
        # result = list(employees_attendance.values())
        # result = sorted(list(employees_attendance.values()), key=lambda x: x['department'])
        result = sorted(list(employees_attendance.values()),
                        key=lambda x: str(x['department']) if isinstance(x['department'], bool) else x['department'])
        print(employees_attendance)
        workbook = xlwt.Workbook(encoding='utf-8')
        worksheet = workbook.add_sheet('Attendance Report')

        attendance_dates = sorted(set([att_date for emp_att in result for att_date in emp_att['check_in']]))

        # Add report title, address and date range
        title_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
        num_columns = 5 + len(attendance_dates) - 1
        worksheet.write_merge(0, 0, 0, num_columns, 'Bay Emporium Ltd.', title_style)
        worksheet.write_merge(1, 1, 0, num_columns, '21 Hazaribagh, Dhaka - 1209.', title_style)
        date_range = f"{self.date_from} to {self.date_to}"
        worksheet.write_merge(2, 2, 0, num_columns, date_range, title_style)

        header_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
        date_style = xlwt.easyxf(num_format_str='yyyy-mm-dd')

        # Adjust row numbers for headers and data
        header_row = 4
        data_start_row = 5

        # worksheet.write(header_row, 0, 'Employee ID', header_style)
        worksheet.write(header_row, 1, 'Name', header_style)
        worksheet.write(header_row, 2, 'Designation', header_style)
        worksheet.write(header_row, 3, 'Department', header_style)
        worksheet.write(header_row, 4, 'Join Date', header_style)
        ##########
        num_leave_columns = 3
        num_columns += num_leave_columns
        worksheet.write(header_row, 5 + len(attendance_dates), 'Casual Leave', header_style)
        worksheet.write(header_row, 6 + len(attendance_dates), 'Sick Leave', header_style)
        worksheet.write(header_row, 7 + len(attendance_dates), 'LWP', header_style)
        worksheet.write(header_row, 8 + len(attendance_dates), 'Total Leave', header_style)
        #################

        for i, attendance_date in enumerate(attendance_dates):
            worksheet.write(header_row, i + 5, attendance_date, header_style)

        row = data_start_row
        for employee_attendance in result:
            # employee_id = employee_attendance['employeeId']
            name = employee_attendance['name']
            designation = employee_attendance['designation']
            department = employee_attendance['department']
            join_date = employee_attendance['join_date']
            attendance_records = employee_attendance['check_in']

            ###########
            casual_leave = employee_attendance.get('leaves', {}).get('casual_leave', 0)
            sick_leave = employee_attendance.get('leaves', {}).get('sick_leave', 0)
            lwp = employee_attendance.get('leaves', {}).get('lwp', 0)
            total_leave = employee_attendance.get('leaves', {}).get('total_leave', 0)
            ###########

            # worksheet.write(row, 0, employee_id)
            worksheet.write(row, 1, name)
            worksheet.write(row, 2, designation)
            worksheet.write(row, 3, department)
            worksheet.write(row, 4, join_date.strftime('%Y-%m-%d'), date_style)

            ##########
            worksheet.write(row, 5 + len(attendance_dates), casual_leave)
            worksheet.write(row, 6 + len(attendance_dates), sick_leave)
            worksheet.write(row, 7 + len(attendance_dates), lwp)
            worksheet.write(row, 8 + len(attendance_dates), total_leave)
            ########

            for i, report_attendance_date in enumerate(attendance_dates):
                col = i + 5
                if report_attendance_date in attendance_records:
                    check_in_datetimes = ", ".join(attendance_records[report_attendance_date])
                    worksheet.write(row, col, check_in_datetimes)
                else:
                    worksheet.write(row, col, "", date_style)

            row += 1

        output = BytesIO()
        workbook.save(output)
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'attendance_report.xlsx'
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'attendance.report',
            'target': 'new',
            'res_id': self.id
        }
