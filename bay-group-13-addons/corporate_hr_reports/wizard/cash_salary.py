from odoo import fields, models, api
from datetime import datetime
from calendar import month_name
from calendar import monthrange
from num2words import num2words
import pytz
from pytz import timezone, UTC

class CashSalaryWizard(models.TransientModel):
    _name = 'cash.salary.wizard'
    _description = "Cash Salary Wizard"


    company = fields.Many2one('res.company', string="Company", required=True)
    employee = fields.Many2one('hr.employee', string="Employee", required=True)
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)
    salary_date_from = fields.Date(string="Salary Date From", required=True)
    salary_date_to = fields.Date(string="Salary Date To", required=True)

    @api.onchange('month_selection', 'year')
    def _onchange_month_year(self):
        if self.month_selection and self.year:
            month_index = int(self.month_selection)
            # Calculate date_from and date_to based on selected month and year
            _, last_day = monthrange(int(self.year), month_index)
            self.salary_date_from = f"{self.year}-{month_index:02d}-01"
            self.salary_date_to = f"{self.year}-{month_index:02d}-{last_day}"

    @api.onchange('salary_date_from', 'salary_date_to', 'company')
    def _onchange_employee_domain(self):
        domain = []
        if self.salary_date_from and self.salary_date_to and self.company:
            # Find employees with salary details within the selected date range
            salary_detail_employees = self.env['salary.details'].search([
                ('salary_month', '>=', self.salary_date_from),
                ('salary_month', '<=', self.salary_date_to),
            ]).mapped('employee.id')

            # Filter employees who have an active contract and salary_option is 'cash'
            employees = self.env['hr.employee'].search([
                ('id', 'in', salary_detail_employees),
                ('contract_id.state', '=', 'open'),
                ('contract_id.salary_option', '=', 'cash'),
                ('company_id', '=', self.company.id),
            ])

            domain = [('id', 'in', employees.ids)]
        return {'domain': {'employee': domain}}

    def num_to_indian_words(self, number):
        words = num2words(number, lang='en_IN')
        words = words.replace(',', '')  # Remove any commas
        # Replace "and" with space if necessary
        words = words.replace(' and', '')
        words = ' '.join(word.capitalize() for word in words.split())
        words += ' Taka Only'
        return words

    def cash_salary_print(self):
        user_tz = self.env.user.tz or 'Asia/Dhaka'
        self.ensure_one()
        # Fetch salary details for the selected employee within the date range
        salary_details = self.env['salary.details'].search([
            ('employee', '=', self.employee.id),
            ('salary_month', '>=', self.salary_date_from),
            ('salary_month', '<=', self.salary_date_to),
        ])
        # Prepare data for the report
        report_data = {
            'employee_id': self.employee.employee_id_serial,
            'employee_name': self.employee.name,
            'bank_name': 'Cash',
            'bank_account_no': '',
            'designation': self.employee.job_id.name,
            'concern_name': self.company.name,
            'department': self.employee.department_id.name,
            'consolidated_salary': salary_details.consolidated,
            'basic_salary': salary_details.basic_salary,
            'house_rent_allowance': salary_details.house_rent,
            'medical_allowance': salary_details.medical,
            'transport_allowance': salary_details.transport,
            'other_allowance': salary_details.allowance,
            'arrear_ot': salary_details.ot,
            'total_salary': salary_details.salary_pay,
            'advance': salary_details.advance,
            'income_tax': salary_details.tds,
            'other_deduction': salary_details.lunch_contribution,
            'total_deduction': salary_details.total_deduction,
            'net_payment': salary_details.consolidated,
            'amount_in_words': self.num_to_indian_words(salary_details.consolidated),  # Function to convert amount to words
        }
        def get_local_time(utc_time, tz_str):
            if not utc_time:
                return None
            utc_time = pytz.utc.localize(utc_time)
            local_tz = timezone(tz_str)
            return utc_time.astimezone(local_tz).strftime('%d-%m-%Y %H:%M')
        confirm_date = get_local_time(salary_details.confirm_date, user_tz)
        hr_approved_date = get_local_time(salary_details.hr_approved_date, user_tz)
        accounts_approved_date = get_local_time(salary_details.accounts_approved_date, user_tz)
        finance_approved_date = get_local_time(salary_details.finance_approved_date, user_tz)
        management_approved_date = get_local_time(salary_details.management_approved_date, user_tz)
        approval_dates = {
            'confirm_date': confirm_date,
            'hr_approved_date': hr_approved_date,
            'accounts_approved_date': accounts_approved_date,
            'finance_approved_date': finance_approved_date,
            'management_approved_date': management_approved_date
        }
        company_info = {
            'company': self.company.name,
            'month': self.salary_date_from.strftime('%B'),
            'year': self.year,
            'logo': self.company.logo,
            'forward_signatory_designation_one': self.company.forward_signatory_designation_one,
            'forward_signatory_designation_two': self.company.forward_signatory_designation_two,
            'signatory': self.company.forward_signatory_one.signature,
            'signatory_two': self.company.forward_signatory_two.signature,
            'forward_signatory_designation_one_name': self.company.forward_signatory_designation_one_name,
            'forward_signatory_designation_two_name': self.company.forward_signatory_designation_two_name,
        }
        data = {
            'report_data': report_data,
            'company_info': company_info,
            'approval_dates': approval_dates
        }
        print("data", data)
        # Render the report
        return self.env.ref('corporate_hr_reports.action_cash_salary_report').report_action(self, data=data)

