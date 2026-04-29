from odoo import models, fields, api
from odoo.addons.test_convert.tests.test_env import record
from num2words import num2words
from datetime import datetime


class PromotionIncrement(models.TransientModel):
    _name = 'promotion.increments.wizard'
    _description = "Promotion Increment"

    company_id = fields.Many2one('res.company', string="Company", required=True)
    employee_id = fields.Many2many('hr.employee', string="Employee", domain="[('company_id', '=', company_id)]")
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    promotion_status = fields.Selection([('no', 'No'), ('increment', 'Increment'), ('promotion', 'Promotion'),
                                         ('promotion-increment', 'Promotion-Increment'), ('demotion', 'Demotion')],
                                        default='', string="Promotion Status", required=True)
    letter_issue_date = fields.Date(string="Letter Issue Date", required=True)
    letter_reference = fields.Char(string="Letter Reference", default='BG/HO/HRA/1028/PROM-INC/2025/')
    promotion_increment_signatory = fields.Many2one('hr.employee', string="Promotion Increment Signatory",
                                                    required=True)
    signatory_designation = fields.Char(string="Signatory Designation",)

    @api.onchange('company_id', 'promotion_status')
    def _onchange_employee_domain(self):
        domain = [('company_id', '=', self.company_id.id if self.company_id else False)]

        if self.promotion_status and self.promotion_status != 'no':
            # Get employees with salary increments matching the selected promotion status
            increment_records = self.env['salary.increment'].search([
                ('promotion_status', '=', self.promotion_status),
                ('company_id', '=', self.company_id.id if self.company_id else False)
            ])
            employee_ids = increment_records.mapped('employee_id').ids
            domain.append(('id', 'in', employee_ids))

        return {'domain': {'employee_id': domain}}

    def num_to_indian_words(self, number):
        words = num2words(number, lang='en_IN')
        words = words.replace(',', '')  # Remove any commas
        # Replace "and" with space if necessary
        words = words.replace(' and', '')
        words = ' '.join(word.capitalize() for word in words.split())
        words += ' Taka Only'
        return words

    def get_employee_data(self):
        """
        Fetch employee salary increment/promotion data based on wizard filters
        Returns:
            list: Dictionary of employee data matching the criteria
        """
        self.ensure_one()

        # Base domain for salary increments
        domain = [
            ('company_id', '=', self.company_id.id),
            # ('state', '=', 'confirm'),
            ('effective_date', '>=', self.date_from),
            ('effective_date', '<=', self.date_to),
        ]

        # Add promotion status filter if specified
        if self.promotion_status:
            domain.append(('promotion_status', '=', self.promotion_status))

        # Add specific employees filter if selected
        if self.employee_id:
            domain.append(('employee_id', 'in', self.employee_id.ids))

        # Search for matching salary increments
        increments = self.env['salary.increment'].search(domain)
        print('increments :', increments)
        # Prepare result data structure
        employee_data = []
        for increment in increments:
            employee = increment.employee_id
            if not employee:
                continue
            employee_data.append({
                'employee_id': increment.employee_id.id,
                'gender': increment.employee_id.gender,
                'employee_name': increment.employee_id.name,
                'employee_code': increment.emp_id,
                'current_designation': increment.job_id.name,
                'department_name': increment.employee_id.department_id.name if increment.employee_id else '',
                'new_designation': increment.promoted_job_id.name if increment.promoted_job_id else '',
                'previous_salary': increment.previous_salary,
                'new_salary_str': self.num_to_indian_words(increment.salary),
                'new_salary': increment.salary,
                'increment_amount': increment.increment_amount,
                'promotion_status': increment.promotion_status,
                'effective_date': increment.effective_date.strftime("%B %d, %Y") if increment.effective_date else '',
                'company': increment.company_id.name,
                "letter_issue_date": self.letter_issue_date.strftime("%d %B, %Y"),
                "letter_reference": self.letter_reference,
            })
        # If no specific employees selected, include all company employees (even without increments)
        if not self.employee_id and (not self.promotion_status or self.promotion_status == 'promotion-increment'):
            pass
        elif not self.employee_id:
            employee_domain = [('company_id', '=', self.company_id.id)]
            all_employees = self.env['salary.increment'].search(domain)
            # Add employees without increments
            employees_with_data = {data['employee_id'] for data in employee_data}
            for employee in all_employees:
                if employee.id not in employees_with_data:
                    employee_data.append({
                        'employee_id': employee.employee_id,
                        'employee_name': employee.employee_id.name,
                        'gender': employee.employee_id.gender,
                        'employee_code': employee.employee_id.employee_id_serial,
                        'current_designation': employee.job_id.name if employee.job_id else '',
                        'department_name': increment.employee_id.department_id.name if increment.employee_id else '',
                        'new_designation': employee.promoted_job_id.name if employee.promoted_job_id else '',
                        'previous_salary': employee.contract_id.wage if employee.contract_id else 0,
                        'new_salary_str': self.num_to_indian_words(employee.salary),
                        'new_salary': employee.salary,
                        'increment_amount': employee.increment_amount,
                        'promotion_status': employee.promotion_status,
                        'effective_date': employee.effective_date.strftime(
                            "%B %d, %Y") if employee.effective_date else '',
                        'company': self.company_id.name,
                        "letter_issue_date": self.letter_issue_date.strftime("%d %B, %Y"),
                        "letter_reference": self.letter_reference,
                    })
        print('employee_data :', employee_data)
        return self.env.ref('salary_details.action_salary_increment_promotion_report').report_action(self, data={
            'employees': employee_data,
            'doc_ids': self.ids,
            'doc_model': 'promotion.increments.wizard',
            'docs': self,
            'format_date': lambda date: fields.Date.to_string(date) if date else '',
            'company_data': {  # More structured company data
                'id': self.company_id.id,
                'name': self.company_id.name,
                'cc_information': self.company_id.cc_information or ''
            },
            'signatory': {  # Explicitly pass signatory info
                'name': self.promotion_increment_signatory.name if self.promotion_increment_signatory else '',
                'title': self.promotion_increment_signatory.job_title if self.promotion_increment_signatory else '',
                'company': self.promotion_increment_signatory.company_id.name if self.promotion_increment_signatory else '',
                'designation': self.signatory_designation or ''
            },
        })
