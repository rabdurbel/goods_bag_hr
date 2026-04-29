from odoo import fields, models, api
import xlsxwriter
from datetime import datetime, timedelta, date
import io
import base64
from dateutil.relativedelta import relativedelta
from odoo.exceptions import ValidationError


class BonusSalarySheetReports(models.TransientModel):
    _name = "bonus.salary.sheet.report.wizard"
    _description = "Bonus Salary Sheet Reports Wizard"

    year = fields.Selection(
        [(str(year), str(year)) for year in range(2010, datetime.now().year + 1)],
        string="Year",
        required=True
    )
    company = fields.Many2one('res.company', string="Company", required=True)
    festival_date = fields.Date(string="Festival Date", required=True)
    religion = fields.Selection(
        [('islam', 'Islam'), ('sanatan', 'Hindu'), ('christianity', 'Christian'), ('buddhism', 'Buddhism'),
         ('others', 'Other')], required=True)
    festival_name = fields.Char(string="Festival Name", required=True)
    bonus_percent = fields.Integer(string="Bonus %", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def days_in_month(self, dt):
        next_month = dt.replace(day=28) + relativedelta(days=4)  # Move to the 1st of next month, then back one day
        return (next_month - relativedelta(days=next_month.day)).day

    def festival_bonus_sheet(self):
        company_name = self.company.name
        company_address = ', '.join(filter(None, [self.company.street, self.company.city, self.company.country_id.name]))
        excel_file = io.BytesIO()
        # Create a new Excel workbook and add a worksheet
        workbook = xlsxwriter.Workbook(excel_file)
        worksheet = workbook.add_worksheet('Bonus Sheet')
        summary_sheet = workbook.add_worksheet('Summary Sheet')
        # Set cell formats
        centered_format = workbook.add_format({'align': 'center'})
        bold_format = workbook.add_format({'bold': True})
        # Write company details to the worksheet
        company_details = f"{company_name}\n{company_address}\n {self.festival_name} Festival Bonus - {self.year}"
        summary_sheet.merge_range('A1:F3', company_details, centered_format)
        worksheet.merge_range('A1:L3', company_details, centered_format)
        worksheet.set_row(0, 20)  # Set row height
        summary_sheet.write(3, 0, 'Sl No.', bold_format)
        summary_sheet.write(3, 1, 'Department', bold_format)
        summary_sheet.write(3, 2, 'Number of Human Resources', bold_format)
        summary_sheet.write(3, 3, 'Gross Salary', bold_format)
        summary_sheet.write(3, 4, 'Festival Bonus', bold_format)
        summary_sheet.write(3, 5, 'Remarks', bold_format)
        headers = ['ID', 'Name', 'Designation', 'Joining Date', 'Festival Date', 'Total Day',
                   'Service Length (Year)', 'Service Length (Month)', 'Service Length (Day)', 'Gross Salary',
                   'Festival Bonus', 'Remarks']
        # Write headers to the worksheet
        for col, header in enumerate(headers):
            worksheet.write(3, col, header, bold_format)
        employee_data = self.get_employee_data()
        row_index = 4
        for department, employees in employee_data.items():
            # Write department name
            worksheet.write(row_index, 0, department, bold_format)
            row_index += 1
            total_gross_salary = 0
            total_festival_bonus = 0
            for employee_info in employees:
                # Write employee data to the worksheet
                for col, data in enumerate(employee_info.values()):
                    worksheet.write(row_index, col, data)
                total_gross_salary += employee_info['gross_salary']
                total_festival_bonus += float(employee_info['festival_bonus'])
                row_index += 1
            worksheet.write(row_index, 0, f"Sub-Total {department}", bold_format)
            worksheet.write(row_index, 9, total_gross_salary, bold_format)
            worksheet.write(row_index, 10, total_festival_bonus, bold_format)
            row_index += 1
        # Generate and write department summary to the summary sheet
        department_summary = self.generate_department_summary(employee_data)
        row = 4
        for i, (department, summary) in enumerate(department_summary.items(), start=1):
            summary_sheet.write(row, 0, i)
            summary_sheet.write(row, 1, department)
            summary_sheet.write(row, 2, summary['total_employees'])
            summary_sheet.write(row, 3, summary['total_gross_salary'])
            summary_sheet.write(row, 4, summary['total_festival_bonus'])
            summary_sheet.write(row, 5, '')
            row += 1
        total_employees_all = sum(summary['total_employees'] for summary in department_summary.values())
        total_gross_salary_all = sum(summary['total_gross_salary'] for summary in department_summary.values())
        total_festival_bonus_all = sum(summary['total_festival_bonus'] for summary in department_summary.values())
        summary_sheet.write(row, 1, 'Total', bold_format)
        summary_sheet.write(row, 2, total_employees_all, bold_format)
        summary_sheet.write(row, 3, total_gross_salary_all, bold_format)
        summary_sheet.write(row, 4, total_festival_bonus_all, bold_format)
        workbook.close()
        excel_file.seek(0)
        self.write({
            'excel_file': base64.b64encode(excel_file.read()),
            'file_name': 'Bonus_Sheet.xlsx'
        })
        excel_file.close()
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'bonus.salary.sheet.report.wizard',
            'target': 'new',
            'res_id': self.id
        }

    def get_employee_data(self):
        employees = self.env['hr.employee'].search([
            # ('company_id', '=', self.company.id),
            ('contract_id.state', '=', 'open'),
            ('contract_id.cost_center', '=', self.company.id),
            ('religion', '=', self.religion)
        ])
        employee_data = {}
        for employee in employees:
            department_name = employee.department_id.name
            if department_name not in employee_data:
                employee_data[department_name] = []
            # Process employee data here
            initial_employment_date = employee.initial_employment_date
            if not initial_employment_date:
                raise ValidationError("Employee '%s' does not have an Join date defined." % employee.name)
            festival_date = self.festival_date
            joining_date_formatted = initial_employment_date.strftime("%d-%m-%y")
            festival_date_formatted = festival_date.strftime("%d-%m-%y")
            service_length = relativedelta(festival_date, initial_employment_date)
            service_length_years = service_length.years
            service_length_months = service_length.months
            service_length_days = service_length.days
            print("service_length", service_length)
            total_days = 0
            total_days += service_length.years * 365  # Assuming 365 days in a year
            for month in range(1, service_length.months + 1):
                total_days += self.days_in_month(initial_employment_date + relativedelta(months=month))
            total_days += service_length.days
            if service_length.years > 0 or (service_length.years == 0 and service_length.months >= 6):
                festival_bonus = 0
                gross_salary = 0
                if service_length_years >= 1:
                    # If service length is one year or more, calculate bonus based on percentage
                    gross_salary = employee.contract_id.wage  # Assuming gross salary is stored in contract
                    festival_bonus = gross_salary * self.bonus_percent / 100
                elif service_length_years == 0 and service_length_months >= 6:
                    # If service length is at least 6 months within the same year, calculate bonus based on months
                    gross_salary = employee.contract_id.wage  # Assuming gross salary is stored in contract
                    festival_bonus = ((gross_salary * self.bonus_percent / 100) / 12) * service_length_months
                employee_info = {
                    'sl_no': employee.employee_id_serial,
                    'name': employee.name,
                    'designation': employee.job_title or '',
                    'joining_date': joining_date_formatted,
                    'festival_date': festival_date_formatted,
                    'total_day': total_days,  # Calculate total days
                    'service_length_year': service_length_years,  # Calculate service length in years
                    'service_length_month': service_length_months,  # Calculate service length in months
                    'service_length_day': service_length_days,  # Calculate service length in days
                    'gross_salary': gross_salary,  # Fetch gross salary
                    'festival_bonus': "{:.2f}".format(festival_bonus),  # Calculate festival bonus
                    'remarks': ''  # Add any remarks if needed
                }
                # employee_data.append(employee_info)
                employee_data[department_name].append(employee_info)
        print("employee data", employee_data)
        return employee_data

    def generate_department_summary(self, employee_data):
        department_summary = {}  # Dictionary to store department-wise summary information
        for department, employees in employee_data.items():
            total_gross_salary = sum(employee['gross_salary'] for employee in employees)
            total_festival_bonus = sum(float(employee['festival_bonus']) for employee in employees)
            department_summary[department] = {
                'total_employees': len(employees),
                'total_gross_salary': total_gross_salary,
                'total_festival_bonus': total_festival_bonus
            }
        return department_summary
