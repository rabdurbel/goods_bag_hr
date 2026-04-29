import pytz
from odoo import fields, models, api, exceptions, _
from io import BytesIO
import base64
import xlsxwriter
from datetime import datetime, timedelta


class DailyAllEmployeeAttendanceReportWizard(models.TransientModel):
    _name = 'daily.all.employee.attendance.report.wizard'
    _description = "Daily All Employee Attendance Report"

    @api.onchange('company')
    def onchange_company_id(self):
        for res in self:
            return {'domain': {'department': [('company_id', '=', res.company.id)]}}

    date = fields.Date(string="Date")
    company = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company, required=True )
    department = fields.Many2one('hr.department', string="Department")

    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File', size=64)

    def action_daily_all_employee_attendance_report(self):
        """ daily all employee attendance report object method """
        filename = 'Daily All Employee Attendance Report'

        file_data = BytesIO()
        workbook = xlsxwriter.Workbook(file_data)
        worksheet = workbook.add_worksheet()
        # data = self.action_daily_all_employee_attendance_sql()
        data = self.get_employee_attendance_data()
        self._excel_daily_all_employee_attendance_report(data, worksheet, workbook)

        workbook.close()
        file_data.seek(0)

        file_base64 = base64.b64encode(file_data.read())
        file_name = filename + '.xlsx'
        export_id = self.create({'excel_file': file_base64, 'file_name': file_name})

        return {
            'name': 'Daily Sale Data Report',
            'view_mode': 'form',
            'res_id': export_id.id,
            'res_model': 'daily.all.employee.attendance.report.wizard',
            'view_type': 'form',
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    def get_employee_attendance_data(self):
        # Use Odoo ORM to fetch employees with open contracts
        employee_domain = [
            ('contract_ids.state', '=', 'open'),
            ('company_id', '=', self.company.id)
        ]
        if self.department:
            employee_domain.append(('department_id', '=', self.department.id))
        employees_with_open_contracts = self.env['hr.employee'].search(employee_domain)

        # Fetch attendance data for the selected employees
        employee_data = []
        department_data = {}
        for employee in employees_with_open_contracts:
            department_name = employee.department_id.name or 'No Department'
            department_priority = employee.department_id.department_priority or 1000
            if department_name not in department_data:
                department_data[department_name] = {
                    'priority': department_priority,
                    'employees': []
                }
            # Use Odoo ORM to fetch attendance data for each employee
            attendance_domain = [
                ('check_in', '>=', self.date),
                ('check_in', '<=', self.date),
                ('employee_id', '=', employee.id)
            ]
            attendance_records = self.env['hr.attendance'].search(attendance_domain)
            # dhaka_tz = pytz.timezone('Asia/Dhaka')
            if attendance_records:
                for record in attendance_records:
                    department_data[department_name]['employees'].append({
                        'emp_id': employee.employee_id_serial,
                        'emp_name': employee.name,
                        'emp_job_title': employee.job_title,
                        'check_in_time': record.check_in,
                        'check_out_time': record.check_out,
                        'worked_hours': record.worked_hours,
                    })
            else:
                department_data[department_name]['employees'].append({
                    'emp_id': employee.employee_id_serial,
                    'emp_name': employee.name,
                    'emp_job_title': employee.job_title,
                    'check_in_time': None,
                    'check_out_time': None,
                    'worked_hours': 0,
                })
        # Sort department data based on department priority
        sorted_department_data = dict(sorted(department_data.items(), key=lambda x: x[1]['priority']))
        # Optional: if you need just the sorted employee data (without priority info)
        sorted_employee_data = {}
        for department, info in sorted_department_data.items():
            sorted_employee_data[department] = info['employees']
        return sorted_employee_data

    # def action_daily_all_employee_attendance_sql(self):
    #     """ Object Method """
    #     if self.department:
    #         department = '(%s)' % ','.join(map(repr, [self.department.id]))
    #     else:
    #         department = tuple(self.env['hr.department'].search([('company_id', '=', self.company.id)]).ids)
    #
    #     final_sql = """
    #             select
    #                 rco.name as company_name,
    #                 hrd.name as department_name,
    #                 hre.name as emp_name,
    #                 hre.job_title as emp_job_title,
    #                 hre.employee_id_serial as emp_id,
    #                 hra.check_in as check_in_time,
    #                 hra.check_out as check_out_time,
    #                 hra.worked_hours as worked_hours
    #             from hr_employee as hre
    #                 left join hr_attendance as hra on hre.id = hra.employee_id
    #                 left join hr_department as hrd on hre.department_id = hrd.id
    #                 left join res_company as rco on hre.company_id = rco.id
    #             where
    #                date_trunc('day', hra.check_in) = '%s'
    #                and rco.id = %s
    #                and hrd.id in %s
    #             order by hrd.name
    #
    #     """ % (self.date, self.company.id, department)
    #     self.env.cr.execute(final_sql)
    #     results = self.env.cr.dictfetchall()
    #     print(final_sql)
    #     return results

    def _excel_daily_all_employee_attendance_report(self, data, worksheet, workbook):
        """ Method to generate excel report for daily all employee attendance report """
        dhaka_tz = pytz.timezone('Asia/Dhaka')
        header_style_top = workbook.add_format(
            {'align': 'center', 'border': True, 'font_name': 'Arial', 'font_color': 'black', 'bold': True,
             'font_size': 18})
        upper_header_style_center = workbook.add_format(
            {'align': 'center', 'border': True, 'font_name': 'Arial', 'font_color': 'black', 'bold': True,
             'font_size': 11})
        data_style_right = workbook.add_format(
            {'font_name': 'Arial', 'font_color': 'black', 'align': 'right'})
        data_style_center = workbook.add_format(
            {'font_name': 'Arial', 'font_color': 'black', 'align': 'center'})
        sl_data_style_center = workbook.add_format(
            {'font_name': 'Arial', 'border': True, 'font_color': 'black', 'align': 'center'})
        data_style_left = workbook.add_format(
            {'font_name': 'Arial', 'font_color': 'black', 'align': 'center', 'border': True, })
        top_style_left = workbook.add_format(
            {'font_name': 'Arial', 'font_color': 'black', 'align': 'left'})

        worksheet.merge_range(0, 0, 1, 6, self.company.name, header_style_top)
        worksheet.merge_range(3, 4, 3, 5, self.date.strftime("%d-%m-%Y"), top_style_left)

        company_data = self.env['res.company'].browse(self.env.company.id)
        street = company_data.street
        street2 = company_data.street2
        city = company_data.city
        # state = company_data.state_id.name
        country = company_data.country_id.name
        company_addr = f"{street}, {street2}, {city}, {country}"

        worksheet.merge_range(2, 0, 2, 6, company_addr, data_style_center)
        worksheet.merge_range(3, 0, 3, 3, "Attendance Information Date : ", data_style_right)

        row = 5
        col = 0
        worksheet.merge_range(row, col, row + 1, col, "SL", upper_header_style_center)
        col = col + 1
        worksheet.merge_range(row, col, row + 1, col, "Emp Id", upper_header_style_center)
        col = col + 1
        worksheet.set_column(2, 2, 20)
        worksheet.merge_range(row, col, row + 1, col, "Employee Name", upper_header_style_center)
        col = col + 1
        worksheet.set_column(3, 2, 20)
        worksheet.merge_range(row, col, row + 1, col, "Designation", upper_header_style_center)
        col = col + 1
        worksheet.set_column(4, 2, 20)
        worksheet.merge_range(row, col, row + 1, col, "In Time", upper_header_style_center)
        col = col + 1
        worksheet.set_column(5, 2, 20)
        worksheet.merge_range(row, col, row + 1, col, "Out Time", upper_header_style_center)
        col = col + 1
        worksheet.merge_range(row, col, row + 1, col, "Work", upper_header_style_center)

        line = 1
        row = 7
        for department_name, employee_records in data.items():
            worksheet.merge_range(row, 0, row, 6, f"Department: {department_name}", upper_header_style_center)
            row += 1
            for single_record in employee_records:
                col = 0
                worksheet.write(row, col, line, sl_data_style_center)
                line += 1
                col = col + 1
                worksheet.write(row, col, single_record['emp_id'], data_style_left)
                col = col + 1
                worksheet.set_column(2, 1, 20)
                worksheet.write(row, col, single_record['emp_name'], data_style_left)
                col = col + 1
                worksheet.set_column(3, 1, 20)
                worksheet.write(row, col, single_record['emp_job_title'], data_style_left)
                col = col + 1
                worksheet.set_column(4, 1, 20)
                if single_record['check_in_time']:
                    worksheet.write(row, col, single_record['check_in_time'].strftime("%H:%M"), data_style_left)
                # worksheet.write(row, col, check_in_dhaka.strftime("%H:%M"), data_style_left)
                col = col + 1
                worksheet.set_column(5, 1, 20)
                if single_record['check_out_time']:
                    worksheet.write(row, col, single_record['check_out_time'].strftime("%H:%M"), data_style_left)
                # worksheet.write(row, col, check_out_dhaka.strftime("%H:%M"), data_style_left)
                col = col + 1
                worksheet.write(row, col,
                                '{0:02.0f}:{1:02.0f}'.format(*divmod(float(single_record['worked_hours']) * 60, 60)),
                                data_style_left)
                row += 1

