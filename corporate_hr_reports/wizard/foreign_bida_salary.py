from odoo import models, fields, api
from datetime import datetime, timedelta, date
from calendar import month_name
from calendar import monthrange


class ForeignBidaSalary(models.TransientModel):
    _name = 'foreign.bida.salary'
    _description = "Foreign BIDA salary report"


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

    def bida_salary_generate(self):
        # Fetch salary records based on the selected date range and company
        salary_records = self.env['foreign.salary.bida'].search([
            ('company', '=', self.company.id),
            ('salary_month', '>=', self.date_from),
            ('salary_month', '<=', self.date_to),
            ('salary_held_up', 'in', ['approved', 'held-up-approved'])
        ])
        # Prepare data for the report
        report_data = []
        for record in salary_records:
            report_data.append({
                'employee': record.employee.name,
                'designation': record.designation,
                'department': record.department.name,
                'join_date': record.join_date,
                'payable_days': record.payable_days,
                'basic_salary': record.basic_salary,
                'house_rent': record.house_rent,
                'medical': record.medical,
                'conveyance': record.conveyance,
                'allowance': record.allowance,
                'gross_salary': record.gross_salary,
                'attendance_salary': record.attendance_salary,
                'salary_pay': record.salary_pay,
                'advance': record.advance,
                'tds': record.tds,
                'total_deduction': record.total_deduction,
                'net_pay': record.net_pay,
                'salary_month': record.salary_month,
                'state': record.state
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
        return self.env.ref('corporate_hr_reports.action_foreign_bida_salary_report').report_action(self, data=data)

