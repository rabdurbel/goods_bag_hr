from odoo import api, fields, models, _
from collections import defaultdict
import xlwt
from xlwt import Borders, Pattern, Alignment
from datetime import datetime, timezone
import base64
from io import BytesIO
import pytz


class MonthlySalaryReport(models.TransientModel):
    _name = 'monthly.salary.report'

    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    company = fields.Many2one('res.company', string="Company")
    department = fields.Many2one('hr.department', string="Department")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def monthly_salary_report_generate(self):
        # search for all payslips in the given date range and for the selected company
        search_domain = [
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to),
            ('employee_id.company_id', '=', self.company.id),
        ]
        # when select department then show that department employee data
        if self.department:
            search_domain.append(('employee_id.department_id', '=', self.department.id))
        all_payslip = self.env['hr.payslip'].search(search_domain)
        # create an empty list to store the data for the report
        data = {}
        # loop through all payslips and extract the necessary data
        for payslip in all_payslip:
            employee = payslip.employee_id
            join_date = employee.initial_employment_date
            if join_date:
                join_date = join_date.strftime('%d/%m/%Y')
            # Add the values for Advance/Shortage, TDS, Lunch Contribution, Total Deduction
            advance_shortage = payslip.line_ids.filtered(lambda line: line.code == 'Advance/Shortage').total
            tds = payslip.line_ids.filtered(lambda line: line.code == 'TDS').total
            lunch_contribution = payslip.line_ids.filtered(lambda line: line.code == 'Meal').total
            total_deduction = advance_shortage + tds + lunch_contribution
            # department wise data show
            department = employee.department_id.name or 'No Department'
            if department not in data:
                data[department] = []
            data[department].append({
                'name': employee.name,
                'designation': employee.job_id.name,
                'department': employee.department_id.name,
                'join_date': join_date,
                # payable
                'basic_salary': payslip.line_ids.filtered(lambda line: line.code == 'BASIC').total,
                'house_rent': payslip.line_ids.filtered(lambda line: line.code == 'HRA').total,
                'medical_allowance': payslip.line_ids.filtered(lambda line: line.code == 'Medical').total,
                'transport_allowance': payslip.line_ids.filtered(lambda line: line.code == 'Travel').total,
                'other_allowance': payslip.line_ids.filtered(lambda line: line.code == 'Other').total,
                'gross_salary': payslip.line_ids.filtered(lambda line: line.code == 'GROSS').total,
                'attendance_salary': payslip.line_ids.filtered(lambda line: line.code == 'NET').total,
                'arrear_ot': payslip.line_ids.filtered(lambda line: line.category_id.code == 'CAT_ARREAR_OT').total,
                'allowance': payslip.line_ids.filtered(lambda line: line.category_id.code == 'CAT_ALLOWANCE').total,
                'total_salary': payslip.line_ids.filtered(lambda line: line.code == 'NET').total,
                # deduction
                'advance_shortage': advance_shortage,
                'tds': tds,
                'lunch_contribution': lunch_contribution,
                'total_deduction': total_deduction,
            })
        print(data)
        # create a new workbook and worksheet for the report
        workbook = xlwt.Workbook(encoding='utf-8')
        worksheet = workbook.add_sheet('Monthly Salary Report')
        # add title to the worksheet
        title_style = xlwt.easyxf('font: bold 1, color black; align: vert center, horiz center;')
        worksheet.write_merge(0, 0, 0, 18, 'Monthly Salary Report', title_style)
        worksheet.write_merge(1, 1, 0, 18, 'Bay Emporium Ltd.', title_style)
        worksheet.write_merge(2, 2, 0, 18, '21 Hazaribagh, Dhaka - 1209.', title_style)
        date_range = f"{self.date_from} to {self.date_to}"
        worksheet.write_merge(3, 4, 0, 18, date_range, title_style)
        # define header format
        header_format = xlwt.easyxf('font: bold 1, color black; align: vert center, horiz center; pattern: pattern solid, fore_color white;')
        # define the headers for the report
        headers = ['Name', 'Designation', 'Department', 'Joining Date']
        subheaders = ['Basic', 'House rent', 'Medical', 'Transport', 'Others', 'Gross Salary', 'Attendance Salary', 'Arrear/OT', 'Allowance', 'Total Salary']
        deduction_subheaders = ['Advance/Shortage', 'TDS', 'Lunch Contribution', 'Total Deduction']
        # write the headers to the first row of the worksheet, below the title
        header_row = 6
        worksheet.write_merge(header_row, header_row, len(headers), len(headers) + len(subheaders) - 1, 'Payable', header_format)
        worksheet.write_merge(header_row, header_row, len(headers) + len(subheaders), len(headers) + len(subheaders) + len(deduction_subheaders) - 1, 'Deduction', header_format)
        worksheet.write_merge(header_row, header_row, len(headers) + len(subheaders) + len(deduction_subheaders), len(headers) + len(subheaders) + len(deduction_subheaders), 'Consolidated', header_format)
        # write the headers to the first row of the worksheet
        # write the subheaders to the second row of the worksheet
        subheader_row = 7
        for i, header in enumerate(headers):
            worksheet.write(6, i, header, header_format)
        # write the subheaders to the worksheet
        for i, subheader in enumerate(subheaders):
            worksheet.write(subheader_row, i + len(headers), subheader, header_format)
        for i, subheader in enumerate(deduction_subheaders):
            worksheet.write(subheader_row, i + len(headers) + len(subheaders), subheader, header_format)
        # write the data to the worksheet, starting from the second row
        row_num = 8
        for department, employees in data.items():
            for employee in employees:
                worksheet.write(row_num, 0, employee['name'])
                worksheet.write(row_num, 1, employee['designation'])
                worksheet.write(row_num, 2, employee['department'])
                worksheet.write(row_num, 3, employee['join_date'])
                worksheet.write(row_num, 4, employee['basic_salary'])
                worksheet.write(row_num, 5, employee['house_rent'])
                worksheet.write(row_num, 6, employee['medical_allowance'])
                worksheet.write(row_num, 7, employee['transport_allowance'])
                worksheet.write(row_num, 8, employee['other_allowance'])
                worksheet.write(row_num, 9, employee['gross_salary'])
                worksheet.write(row_num, 10, employee['attendance_salary'])
                worksheet.write(row_num, 11, employee['arrear_ot'])
                worksheet.write(row_num, 12, employee['allowance'])
                worksheet.write(row_num, 13, employee['total_salary'])
                # Add the values for Advance/Shortage, TDS, Lunch Contribution, Total Deduction
                worksheet.write(row_num, 14, employee['advance_shortage'])
                worksheet.write(row_num, 15, employee['tds'])
                worksheet.write(row_num, 16, employee['lunch_contribution'])
                worksheet.write(row_num, 17, employee['total_deduction'])
                # Add the consolidated value
                consolidated = employee['total_salary'] - employee['total_deduction']
                worksheet.write(row_num, 18, consolidated)
                row_num += 1
        # save and close the workbook
        output = BytesIO()
        workbook.save(output)
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'monthly_salary_report.xlsx'
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'monthly.salary.report',
            'target': 'new',
            'res_id': self.id
        }


    # def monthly_salary_report_generate(self):
    #     # search for all payslips in the given date range and for the selected company
    #     search_domain = [
    #         ('date_from', '>=', self.date_from),
    #         ('date_to', '<=', self.date_to),
    #         ('employee_id.company_id', '=', self.company.id),
    #     ]
    #     # when select department then show that department employee data
    #     if self.department:
    #         search_domain.append(('employee_id.department_id', '=', self.department.id))
    #     all_payslip = self.env['hr.payslip'].search(search_domain)
    #     # create an empty list to store the data for the report
    #     data = {}
    #     # loop through all payslips and extract the necessary data
    #     for payslip in all_payslip:
    #         employee = payslip.employee_id
    #         join_date = employee.initial_employment_date
    #         if join_date:
    #             join_date = join_date.strftime('%d/%m/%Y')
    #         # Add the values for Advance/Shortage, TDS, Lunch Contribution, Total Deduction
    #         advance_shortage = payslip.line_ids.filtered(lambda line: line.code == 'Advance/Shortage').total
    #         tds = payslip.line_ids.filtered(lambda line: line.code == 'TDS').total
    #         lunch_contribution = payslip.line_ids.filtered(lambda line: line.code == 'Meal').total
    #         total_deduction = advance_shortage + tds + lunch_contribution
    #         # department wise data show
    #         department = employee.department_id.name or 'No Department'
    #         if department not in data:
    #             data[department] = []
    #         data[department].append({
    #             'name': employee.name,
    #             'designation': employee.job_id.name,
    #             'department': employee.department_id.name,
    #             'join_date': join_date,
    #             # payable
    #             'basic_salary': payslip.line_ids.filtered(lambda line: line.code == 'BASIC').total,
    #             'house_rent': payslip.line_ids.filtered(lambda line: line.code == 'HRA').total,
    #             'medical_allowance': payslip.line_ids.filtered(lambda line: line.code == 'Medical').total,
    #             'transport_allowance': payslip.line_ids.filtered(lambda line: line.code == 'Travel').total,
    #             'other_allowance': payslip.line_ids.filtered(lambda line: line.code == 'Other').total,
    #             'gross_salary': payslip.line_ids.filtered(lambda line: line.code == 'GROSS').total,
    #             'attendance_salary': payslip.line_ids.filtered(lambda line: line.code == 'NET').total,
    #             'arrear_ot': payslip.line_ids.filtered(lambda line: line.category_id.code == 'CAT_ARREAR_OT').total,
    #             'allowance': payslip.line_ids.filtered(lambda line: line.category_id.code == 'CAT_ALLOWANCE').total,
    #             'total_salary': payslip.line_ids.filtered(lambda line: line.code == 'NET').total,
    #             # deduction
    #             'advance_shortage': advance_shortage,
    #             'tds': tds,
    #             'lunch_contribution': lunch_contribution,
    #             'total_deduction': total_deduction,
    #         })
    #     print(data)
    #     # create a new workbook and worksheet for the report
    #     workbook = xlwt.Workbook(encoding='utf-8')
    #     worksheet = workbook.add_sheet('Monthly Salary Report')
    #     # define header format
    #     header_format = xlwt.easyxf('font: bold 1, color black; align: vert center, horiz center; pattern: pattern solid, fore_color white;')
    #     # define the headers for the report
    #     headers = ['Name', 'Designation', 'Department', 'Joining Date']
    #     subheaders = ['Basic', 'House rent', 'Medical', 'Transport', 'Others', 'Gross Salary', 'Attendance Salary', 'Arrear/OT', 'Allowance', 'Total Salary']
    #     deduction_subheaders = ['Advance/Shortage', 'TDS', 'Lunch Contribution', 'Total Deduction']
    #     worksheet.write_merge(0, 0, len(headers), len(headers) + len(subheaders) - 1, 'Payable', header_format)
    #     worksheet.write_merge(0, 0, len(headers) + len(subheaders), len(headers) + len(subheaders) + len(deduction_subheaders) - 1, 'Deduction', header_format)
    #     worksheet.write_merge(0, 0, len(headers) + len(subheaders) + len(deduction_subheaders), len(headers) + len(subheaders) + len(deduction_subheaders), 'Consolidated', header_format)
    #     # write the headers to the first row of the worksheet
    #     for i, header in enumerate(headers):
    #         worksheet.write(0, i, header, header_format)
    #     # write the subheaders to the worksheet
    #     for i, subheader in enumerate(subheaders):
    #         worksheet.write(1, i + len(headers), subheader, header_format)
    #     for i, subheader in enumerate(deduction_subheaders):
    #         worksheet.write(1, i + len(headers) + len(subheaders), subheader, header_format)
    #     # write the data to the worksheet, starting from the second row
    #     row_num = 2
    #     for department, employees in data.items():
    #         for employee in employees:
    #             worksheet.write(row_num, 0, employee['name'])
    #             worksheet.write(row_num, 1, employee['designation'])
    #             worksheet.write(row_num, 2, employee['department'])
    #             worksheet.write(row_num, 3, employee['join_date'])
    #             worksheet.write(row_num, 4, employee['basic_salary'])
    #             worksheet.write(row_num, 5, employee['house_rent'])
    #             worksheet.write(row_num, 6, employee['medical_allowance'])
    #             worksheet.write(row_num, 7, employee['transport_allowance'])
    #             worksheet.write(row_num, 8, employee['other_allowance'])
    #             worksheet.write(row_num, 9, employee['gross_salary'])
    #             worksheet.write(row_num, 10, employee['attendance_salary'])
    #             worksheet.write(row_num, 11, employee['arrear_ot'])
    #             worksheet.write(row_num, 12, employee['allowance'])
    #             worksheet.write(row_num, 13, employee['total_salary'])
    #             # Add the values for Advance/Shortage, TDS, Lunch Contribution, Total Deduction
    #             worksheet.write(row_num, 14, employee['advance_shortage'])
    #             worksheet.write(row_num, 15, employee['tds'])
    #             worksheet.write(row_num, 16, employee['lunch_contribution'])
    #             worksheet.write(row_num, 17, employee['total_deduction'])
    #             # Add the consolidated value
    #             consolidated = employee['total_salary'] - employee['total_deduction']
    #             worksheet.write(row_num, 18, consolidated)
    #             row_num += 1
    #     # save and close the workbook
    #     output = BytesIO()
    #     workbook.save(output)
    #     report_data = output.getvalue()
    #     output.close()
    #     excel_file = base64.b64encode(report_data)
    #     self.excel_file = excel_file
    #     self.file_name = 'monthly_salary_report.xlsx'
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'monthly.salary.report',
    #         'target': 'new',
    #         'res_id': self.id
    #     }
