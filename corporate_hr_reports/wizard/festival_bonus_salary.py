from odoo import fields, models, api
import xlsxwriter
from datetime import datetime, timedelta, date
import io
import base64
from dateutil.relativedelta import relativedelta
from odoo.exceptions import ValidationError
from pytz import timezone
import pytz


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
        print("employee data", employee_data)
        print("department_summary", department_summary)
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'bonus.salary.sheet.report.wizard',
            'target': 'new',
            'res_id': self.id
        }

    def get_january_gross_salary(self, employee, year):
        """
        Get the gross salary from December month of the previous year
        """
        try:
            # Create December date for the previous year
            previous_year = int(year) - 1
            december_date = datetime.strptime(f'01-12-{previous_year}', '%d-%m-%Y').date()

            # Search for salary details for December month of the previous year
            salary_record = self.env['salary.details'].search([
                ('employee', '=', employee.id),
                ('salary_month', '>=', december_date),
                ('salary_month', '<', december_date + relativedelta(months=1))
            ], limit=1, order='salary_month desc')

            if salary_record:
                return salary_record.gross_salary
            else:
                # If no December record found, try to find the closest salary record from previous year
                previous_year_start = datetime.strptime(f'01-01-{previous_year}', '%d-%m-%Y').date()
                previous_year_end = datetime.strptime(f'31-12-{previous_year}', '%d-%m-%Y').date()

                alternative_salary = self.env['salary.details'].search([
                    ('employee', '=', employee.id),
                    ('salary_month', '>=', previous_year_start),
                    ('salary_month', '<=', previous_year_end)
                ], limit=1, order='salary_month desc')  # Get the latest salary from previous year

                if alternative_salary:
                    return alternative_salary.gross_salary
                else:
                    # If no previous year salary record found, use current contract wage as fallback
                    return employee.contract_id.wage
        except Exception as e:
            print(f"Error getting December gross salary for {employee.name}: {e}")
            # Fallback to current contract wage
            return employee.contract_id.wage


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
            festival_bonus = 0
            gross_salary = 0
            if service_length.years > 0 or (service_length.years == 0 and service_length.months >= 6):
                if self.religion == 'islam':
                    if service_length_years >= 1:
                        # If service length is one year or more, calculate bonus based on percentage
                        gross_salary = employee.contract_id.wage  # Assuming gross salary is stored in contract
                        festival_bonus = gross_salary * self.bonus_percent / 100
                    elif service_length_years == 0 and service_length_months >= 6:
                        # If service length is at least 6 months within the same year, calculate bonus based on months
                        gross_salary = employee.contract_id.wage  # Assuming gross salary is stored in contract
                        festival_bonus = ((gross_salary * self.bonus_percent / 100) / 12) * service_length_months
                else:
                    # For non-Islam religions: 50% from current contract + 50% from January salary
                    if service_length_years >= 1:
                        # 50% from current contract wage
                        current_gross = employee.contract_id.wage
                        bonus_from_current = current_gross * (self.bonus_percent / 100) * 0.5
                        # 50% from January month's gross salary
                        january_gross = self.get_january_gross_salary(employee, self.year)
                        bonus_from_january = january_gross * (self.bonus_percent / 100) * 0.5

                        gross_salary = current_gross  # Display current gross in report
                        festival_bonus = bonus_from_current + bonus_from_january

                    elif service_length_years == 0 and service_length_months >= 6:
                        # 50% from current contract wage (pro-rated)
                        current_gross = employee.contract_id.wage
                        bonus_from_current = ((current_gross * (
                                    self.bonus_percent / 100)) / 12) * service_length_months * 0.5
                        # 50% from January month's gross salary (pro-rated)
                        january_gross = self.get_january_gross_salary(employee, self.year)
                        bonus_from_january = ((january_gross * (
                                    self.bonus_percent / 100)) / 12) * service_length_months * 0.5
                        gross_salary = current_gross  # Display current gross in report
                        festival_bonus = bonus_from_current + bonus_from_january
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
                    'festival_bonus': int(festival_bonus),  # Calculate festival bonus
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

    def generate_bonus_salary_data(self):
        # Step 1: Get the employee data
        employee_data = self.get_employee_data()

        # Step 2: Iterate over the employee data and write to the new model
        for department_name, employees in employee_data.items():
            for employee in employees:
                # Step 3: Create records in the employee.bonus.salary model
                employee_record = self.env['hr.employee'].search([('employee_id_serial', '=', employee['sl_no'])],limit=1)
                if not employee_record:
                    raise ValidationError("Employee with serial number %s not found." % employee['sl_no'])
                # Step 4: Check if a record already exists in employee.bonus.salary
                festival_date = datetime.strptime(employee['festival_date'], '%d-%m-%y').strftime('%Y-%m-%d')
                joining_date = datetime.strptime(employee['joining_date'], '%d-%m-%y').strftime('%Y-%m-%d')
                # company_id = employee_record.company_id.id
                if employee_record.contract_id and employee_record.contract_id.cost_center:
                    company_id = employee_record.contract_id.cost_center.id
                else:
                    raise ValidationError(
                        "Employee %s does not have a valid contract or cost center." % employee['sl_no']
                    )
                existing_record = self.env['hr.festival.bonus'].search([
                    ('employee', '=', employee_record.id),
                    ('festival_date', '=', festival_date)
                ], limit=1)
                # If record already exists, skip to avoid duplicate entry
                if existing_record:
                    message = f"Record already exists for the festival date: {festival_date}"
                    raise ValidationError(message)
                    # Step 5: Create the record if it does not exist
                self.env['hr.festival.bonus'].create({
                    'employee_serial': employee['sl_no'],
                    'employee': employee_record.id,
                    'department': department_name,
                    'designation': employee['designation'],
                    'joining_date': joining_date,
                    'festival_date': festival_date,
                    'total_days': employee['total_day'],
                    'service_length_year': employee['service_length_year'],
                    'service_length_month': employee['service_length_month'],
                    'service_length_day': employee['service_length_day'],
                    'gross_salary': employee['gross_salary'],
                    'festival_bonus': float(employee['festival_bonus']),
                    'company': company_id,
                    'remarks': employee['remarks'],
                    'state': 'draft',
                })
        # Optionally, return a message to confirm success
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success!',
                'message': 'Employee bonus data has been successfully generated.',
                'type': 'success',
                'sticky': False,
            }
        }

    def bonus_sheet_pdf(self):
        user_tz = self.env.user.tz or 'Asia/Dhaka'
        format_number = self.env['bank.forward']
        company = self.company
        bonus_month = self.festival_date
        approval_dates = {}
        def get_local_time(utc_time, tz_str):
            if not utc_time:
                return None
            utc_time = pytz.utc.localize(utc_time)
            local_tz = timezone(tz_str)
            return utc_time.astimezone(local_tz).strftime('%d-%m-%Y %H:%M')
        bonus_details = self.env['hr.festival.bonus'].search([
            ('company', '=', company.id),
            ('festival_date', '=', bonus_month),
            # ('state', '=', 'm_approved')
        ])
        employee_data = self.get_employee_data()
        department_data = self.generate_department_summary(employee_data)
        company_data = {
            'company_name': company.name,
            'company_street': company.street or '',
            'company_street2': company.street2 or '',
            'company_city': company.city or '',
            'company_country': company.country_id.name or '',
            'bonus_month': self.festival_date.strftime('%B - %Y'),
            'signatory_designation': self.company.signatory_designation,
            'signatory': self.company.signatory.signature,
            'signatory_two': self.company.signatory_two.signature,
        }
        for record in bonus_details:
            confirm_date = get_local_time(record.confirm_date, user_tz)
            hr_approved_date = get_local_time(record.hr_approved_date, user_tz)
            accounts_approved_date = get_local_time(record.accounts_approved_date, user_tz)
            finance_approved_date = get_local_time(record.finance_approved_date, user_tz)
            management_approved_date = get_local_time(record.management_approved_date, user_tz)
            approval_dates = {
                'confirm_date': confirm_date,
                'hr_approved_date': hr_approved_date,
                'accounts_approved_date': accounts_approved_date,
                'finance_approved_date': finance_approved_date,
                'management_approved_date': management_approved_date
            }
        # Render the report (this should link to your template report)
        return self.env.ref('corporate_hr_reports.action_bonus_salary_report').report_action(self, data={
            'employee_data': employee_data,
            'department_data': department_data,
            'company_data': company_data,
            'approval_dates': approval_dates,
        })

    def bonus_top_sheet(self):
        # Fetch the necessary data from the hr.festival.bonus model
        company = self.company
        user_tz = self.env.user.tz or 'Asia/Dhaka'
        bonus_month = self.festival_date
        approval_dates = {}
        def get_local_time(utc_time, tz_str):
            if not utc_time:
                return None
            utc_time = pytz.utc.localize(utc_time)
            local_tz = timezone(tz_str)
            return utc_time.astimezone(local_tz).strftime('%d-%m-%Y %H:%M')
        bonuses = self.env['hr.festival.bonus'].search([
            ('company', '=', self.company.id),
            ('festival_date', '=', self.festival_date),
            # ('salary_held_up', '=', 'approved')  # Only approved bonuses
        ])
        held_up_data = self.calculate_held_up_bonuses()
        print("held-up", held_up_data)
        # Prepare dictionary to store department wise totals
        department_data = {}
        for bonus in bonuses:
            department = bonus.department
            if department not in department_data:
                department_data[department] = {
                    'employee_count': 0,
                    'total_gross_salary': 0,
                    'total_festival_bonus': 0
                }
            department_data[department]['employee_count'] += 1
            department_data[department]['total_gross_salary'] += bonus.gross_salary
            department_data[department]['total_festival_bonus'] += bonus.festival_bonus

            # Prepare the report data structure
        report_data = []
        grand_total_gross_salary = 0
        grand_total_bonus = 0
        sl_no = 1
        for department, data in department_data.items():
            report_data.append({
                'sl_no': sl_no,
                'department': department,
                'employee_count': data['employee_count'],
                'total_gross_salary': data['total_gross_salary'],
                'total_festival_bonus': data['total_festival_bonus'],
                'row_type': 'department',
                'remarks': '',
            })
            sl_no += 1
            grand_total_gross_salary += data['total_gross_salary']
            grand_total_bonus += data['total_festival_bonus']
        # Append the sub totals
        report_data.append({
            'sl_no': '',
            'department': 'Sub-Total',
            'employee_count': sum([data['employee_count'] for data in department_data.values()]),
            'total_gross_salary': grand_total_gross_salary,
            'total_festival_bonus': grand_total_bonus,
            'row_type': 'sub_total',
            'remarks': '',
        })
        # Add held-up bonus totals (single row for all held-up)
        if held_up_data['total_festival_bonus'] > 0:
            report_data.append({
                'sl_no': '',
                'department': 'Held-Up Bonuses',
                'employee_count': held_up_data['employee_count'],
                'total_gross_salary': held_up_data['total_gross_salary'],
                'total_festival_bonus': held_up_data['total_festival_bonus'],
                'row_type': 'held_up',
            })
        # Add Grand Total (Sub-Total minus Held-Up)
        report_data.append({
            'sl_no': '',
            'department': 'Grand Total',
            'employee_count': sum([data['employee_count'] for data in department_data.values()]) - held_up_data[
                'employee_count'],
            'total_gross_salary': grand_total_gross_salary - held_up_data['total_gross_salary'],
            'total_festival_bonus': grand_total_bonus - held_up_data['total_festival_bonus'],
            'row_type': 'grand_total',
        })
        company_data = {
            'company_name': company.name,
            'company_street': company.street or '',
            'company_street2': company.street2 or '',
            'company_city': company.city or '',
            'company_country': company.country_id.name or '',
            'bonus_month': self.festival_date.strftime('%B - %Y'),
            'signatory_designation': self.company.signatory_designation,
            'signatory': self.company.signatory.signature,
            'signatory_two': self.company.signatory_two.signature,
        }
        for record in bonuses:
            confirm_date = get_local_time(record.confirm_date, user_tz)
            hr_approved_date = get_local_time(record.hr_approved_date, user_tz)
            accounts_approved_date = get_local_time(record.accounts_approved_date, user_tz)
            finance_approved_date = get_local_time(record.finance_approved_date, user_tz)
            management_approved_date = get_local_time(record.management_approved_date, user_tz)
            approval_dates = {
                'confirm_date': confirm_date,
                'hr_approved_date': hr_approved_date,
                'accounts_approved_date': accounts_approved_date,
                'finance_approved_date': finance_approved_date,
                'management_approved_date': management_approved_date
            }
        return self.env.ref('corporate_hr_reports.action_bonus_salary_top_sheet_report').report_action(self, data={
            'report_data': report_data,
            'company_data': company_data,
            'approval_dates': approval_dates,
        })

    def calculate_held_up_bonuses(self):
        held_up_records = self.env['hr.festival.bonus'].search([
            ('company', '=', self.company.id),
            ('festival_date', '=', self.festival_date),
            ('salary_held_up', '=', 'held-up')
        ])
        print("held_up_records :", held_up_records)
        total_held_up = {
            'employee_count': 0,
            'total_gross_salary': 0,
            'total_festival_bonus': 0,
        }
        for record in held_up_records:
            total_held_up['employee_count'] += 1
            total_held_up['total_gross_salary'] += record.gross_salary
            total_held_up['total_festival_bonus'] += record.festival_bonus
        return total_held_up