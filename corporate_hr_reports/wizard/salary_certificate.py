from odoo import fields, models, api
from odoo.exceptions import UserError


class SalaryCertificate(models.TransientModel):
    _name = 'salary.certificate.wizard'
    _description = "Salary certificate"

    company = fields.Many2one('res.company', string="Company", required=True)
    employee = fields.Many2one('hr.employee', string="Employee", domain="[('company_id', '=', company)]", required=True)
    date = fields.Date(string="Date", required=True)
    reference = fields.Char(string="REF", default="Ref:HO/BG/SC/1038/2024/0039")
    signatory = fields.Many2one('hr.employee', string="Signatory", required=True)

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

    def salary_certificate_generate(self):
        """
        Function to get all the necessary data for generating the salary certificate report.
        """
        # Ensure employee and company are selected
        num_to_indian_words = self.env['bank.forward']
        format_number_with_commas = self.env['bank.forward']
        if not self.employee or not self.company:
            raise UserError("Please select both company and employee.")
        # Retrieve basic employee information
        employee_data = {
            'employee_name': self.employee.name,
            'joining_date': self.employee.initial_employment_date,
            'designation': self.employee.job_id.name,
            'department': self.employee.department_id.name,
            'company_name': self.employee.company_id.name,
        }
        # Retrieve employee's salary components (assuming you have a contract with salary details)
        contract = self.env['hr.contract'].search([('employee_id', '=', self.employee.id)], limit=1)
        if not contract:
            raise UserError(f"No contract found for {self.employee.name}")
        gross_salary = num_to_indian_words.num_to_indian_words(contract.wage)  # Removed the comma to avoid creating a tuple
        gross_salary_num = contract.wage
        basic_salary = num_to_indian_words.num_to_indian_words(gross_salary_num * 0.6 or 0.0)
        basic_salary_num = contract.wage * 0.6 or 0.0
        house_rent_allowance = num_to_indian_words.num_to_indian_words((basic_salary_num * 0.5) or 0.0)
        house_rent_allowance_num = basic_salary_num * 0.5 or 0.0
        medical_allowance = num_to_indian_words.num_to_indian_words((basic_salary_num * 0.1) or 0.0)
        medical_allowance_num = basic_salary_num * 0.1 or 0.0
        conveyance_allowance = gross_salary_num - basic_salary_num - house_rent_allowance_num - medical_allowance_num
        net_payable = num_to_indian_words.num_to_indian_words(gross_salary_num - contract.tds_amount if gross_salary_num else 0.0)
        net_payable_num = gross_salary_num - contract.tds_amount if gross_salary_num else 0.0
        salary_data = {
            'basic_salary': format_number_with_commas.format_number_with_commas(basic_salary_num) or 0.0,
            'house_rent_allowance': format_number_with_commas.format_number_with_commas(house_rent_allowance_num) or 0.0,
            'medical_allowance': format_number_with_commas.format_number_with_commas(medical_allowance_num) or 0.0,
            'conveyance_allowance': format_number_with_commas.format_number_with_commas(conveyance_allowance) or 0.0,
            'gross_salary': format_number_with_commas.format_number_with_commas(gross_salary_num) or 0.0,
            'tax_deduction': format_number_with_commas.format_number_with_commas(contract.tds_amount) or 0.0,
            'net_payable': format_number_with_commas.format_number_with_commas(net_payable_num),
            'net_payable_word': net_payable
        }

        # Gather report information
        report_data = {
            'employee_data': employee_data,
            'salary_data': salary_data,
            'reference': self.reference,
            'report_date': self.date,
            'signatory_name': self.signatory.name,
            'signatory_designation': self.signatory.job_id.name,
            'signatory_dept': self.signatory.department_id.name,
            'signatory_company': self.signatory.company_id.name,
            'signatory_email': self.signatory.work_email
        }
        return self.env.ref('corporate_hr_reports.action_salary_certificate_report').report_action(self, data={
            'report_datas': report_data})