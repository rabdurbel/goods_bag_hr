from odoo import fields, models, api
from odoo.exceptions import UserError
from calendar import month_name
from calendar import monthrange
from datetime import date, datetime


class TdsDeduction(models.TransientModel):
    _name = 'tds.deduction.wizard'
    _description = "TDS Deduction"

    company = fields.Many2one('res.company', string="Company")
    employee = fields.Many2one('hr.employee', string="Employee", domain="[('company_id', '=', company)]")
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)

    @api.onchange('company')
    def _onchange_company(self):
        if self.company:
            return {
                'domain': {
                    'employee': [('company_id', '=', self.company.id)]
                }
            }
        else:
            return {
                'domain': {
                    'employee': []
                }
            }

    def tds_deduction_generate(self):
        """
        Generate TDS deduction data grouped by company and employee for the selected month and year.
        Returns a dict: {company_id: {company_name, employees: [{employee_name, employee_id, designation, tds}]}}
        """
        SalaryDetails = self.env['salary.details']
        domain = []
        # Filter by company if selected
        if self.company:
            domain.append(('company', '=', self.company.id))
        # Filter by employee if selected
        if self.employee:
            domain.append(('employee', '=', self.employee.id))
        # Filter by month and year
        if self.month_selection and self.year:
            year = int(self.year)
            month = int(self.month_selection)
            start_date = date(year, month, 1)
            end_date = date(year, month, monthrange(year, month)[1])
            domain.append(('salary_month', '>=', start_date))
            domain.append(('salary_month', '<=', end_date))
        domain.append(('tds', '>', 0))  # Ensure we only get records with TDS
        records = SalaryDetails.search(domain)
        result = {}
        for rec in records:
            company_id = rec.company.id if rec.company else False
            if not company_id:
                continue
            if company_id not in result:
                result[company_id] = {
                    'company_name': rec.company.name,
                    'employees': [],
                    'total_tds': 0.0
                }
            result[company_id]['employees'].append({
                'employee_name': rec.employee.name,
                'employee_id': rec.employee.employee_id_serial if rec.employee else '',
                'designation': rec.designation or (
                    rec.employee.job_id.name if rec.employee and rec.employee.job_id else ''),
                'tds': rec.tds
            })
            result[company_id]['total_tds'] += rec.tds or 0.0
        # Format the date in Python before passing to template
        formatted_date = fields.Date.context_today(self).strftime('%d-%m-%Y')
        # Prepare the data for the report
        report_data = {
            'company_data': result,
            'month_selection': month_name[int(self.month_selection)],
            'year': self.year,
            'current_date': formatted_date
        }
        print("TDS Deduction Report Data:", result)  # Debugging line
        return self.env.ref('corporate_hr_reports.action_tds_deduction_report').report_action(self,data={'data': report_data})
