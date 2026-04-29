from odoo import models, fields, api
from datetime import datetime, timedelta, date
from calendar import month_name
from calendar import monthrange


class ForeignCashSalary(models.TransientModel):
    _name = 'foreign.cash.salary.wizard'
    _description = "Foreign cash salary report"


    employee = fields.Many2one('hr.employee', string="Employee")
    company = fields.Many2one('res.company', string="Company", required=True)
    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)

    @api.onchange('month_selection', 'year')
    def _onchange_month_year(self):
        if self.month_selection and self.year:
            month_index = int(self.month_selection)
            # Calculate date_from and date_to based on selected month and year
            _, last_day = monthrange(int(self.year), month_index)
            self.date_from = f"{self.year}-{month_index:02d}-01"
            self.date_to = f"{self.year}-{month_index:02d}-{last_day}"

    def cash_salary_generate(self):
        # Fetch salary records based on the selected date range and company
        domain = [('company', '=', self.company.id),
                  ('salary_month', '>=', self.date_from),
                  ('salary_month', '<=', self.date_to),
                  ('salary_held_up', 'in', ['approved', 'held-up-approved'])]
        if self.employee:
            domain.append(('employee', '=', self.employee.id))
        cash_salaries = self.env['foreign.cash.salary'].search(domain)
        # Prepare data for the report
        report_data = []
        for record in cash_salaries:
            report_data.append({
                'employee': record.employee.name,
                'currency': record.currency,
                'currency_rate': record.currency_rate,
                'gross_salary': record.gross_salary,
                'paid_bida': record.paid_bida,
                'emp_tds': record.emp_tds,
                'company_tds': record.company_tds,
                'remittance_amount': record.remittance_amount,
                'remittance_emp': record.remittance_emp,
                'remittance_company': record.remittance_company,
                'refundable_to_company': record.refundable_to_company,
                'arrear': record.arrear,
                'advance': record.advance,
                'net_payable_cash': record.net_payable_cash,
            })
        company_data = {
            'company_name': self.company.name,
            'company_street': self.company.street or '',
            'company_street2': self.company.street2 or '',
            'company_city': self.company.city or '',
            'company_country': self.company.country_id.name or '',
            'date_from': self.date_from.strftime('%B - %Y'),
            'date_to': self.date_to.strftime('%Y-%m-%d'),
            'signatory_designation': self.company.signatory_designation,
            'signatory': self.company.signatory.signature,
            'signatory_two': self.company.signatory_two.signature,
        }
        data = {'report_data': report_data, 'company_data': company_data}
        print(report_data)
        print(company_data)
        return self.env.ref('corporate_hr_reports.action_foreign_cash_salary_report').report_action(self, data=data)

