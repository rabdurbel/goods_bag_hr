from odoo import fields, models, api, _
from odoo.exceptions import UserError
from odoo.tools import date_utils
from datetime import datetime,date
from dateutil.relativedelta import relativedelta
def _default_date_from(self):
    current_year = date.today().year
    return date(current_year - 1, 7, 1)

def _default_date_to(self):
    current_year = date.today().year
    return date(current_year, 6, 30)

class TdsCertificate(models.TransientModel):
    _name = 'tds.certificate.wizard'
    _description = "TDS certificate"

    company = fields.Many2one('res.company', string="Company", required=True)
    employee = fields.Many2one('hr.employee', string="Employee", domain="[('company_id', '=', company)]", required=True)
    date_from = fields.Date(string="From Date", required=True, default=_default_date_from)
    date_to = fields.Date(string="To Date", required=True, default=_default_date_to)
    date = fields.Date(string="Print Date", required=True, default=lambda self: date.today())
    reference = fields.Char(string="REF", default="Ref:HO/BG/SC/1038/2025/0039")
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

    def tds_certificate_generate(self):
        num_to_indian_words = self.env['bank.forward']
        """Generate salary certificate report"""
        salary_lines = self.env['salary.details'].sudo().search([
            ('employee', '=', self.employee.id),
            ('company', '=', self.company.id),
            ('state', '=', 'm_approved'),
            ('salary_month', '>=', self.date_from),
            ('salary_month', '<=', self.date_to),
        ])
        print("salary lines++++++++++++++++++++", salary_lines)
        # Get festival bonus records for the period
        bonus_lines = self.env['hr.festival.bonus'].sudo().search([
            ('employee', '=', self.employee.id),
            ('company', '=', self.company.id),
            ('state', '=', 'm_approved'),
            ('festival_date', '>=', self.date_from),
            ('festival_date', '<=', self.date_to),
        ])
        # Get salary increment records for the period
        increment_record = self.env['salary.increment'].sudo().search([
            ('employee_id', '=', self.employee.id),
            ('employee_id.contract_id.cost_center', '=', self.company.id),
            ('state', '=', 'confirm'),
            ('effective_date', '>=', self.date_from),
            ('effective_date', '<=', self.date_to),
        ], limit=1)
        print("increment record++++++++++++++++++++", increment_record)
        if not salary_lines:
            raise UserError(_("No approved salary records found for this employee in given period."))
        # Calculate increment-related amounts
        has_increment = bool(increment_record)
        arrear_salary = 0
        total_salary_for_breakdown = 0
        total_basic = 0
        total_house = 0
        total_medical = 0
        total_conveyance = 0
        unpaid_salary_june = 0
        if has_increment:
            print("hello--------------")
            print(f"Effective Date: {increment_record.effective_date}, Type: {type(increment_record.effective_date)}")
            print(f"Date To: {self.date_to}, Type: {type(self.date_to)}")
            print(f"Effective Date <= Date To: {increment_record.effective_date <= self.date_to}")
            print(f"Effective Date > Date To: {increment_record.effective_date > self.date_to}")
            if increment_record.effective_date <= self.date_to:
                print("INCREMENT BLOCK: Effective date is WITHIN the period")
                # Get the increment record
                increment = increment_record
                unpaid_salary_june = increment.salary
                # Calculate total salary for breakdown: previous_salary * 6 + salary * 6
                total_salary_for_breakdown = (increment.previous_salary * 6) + (increment.salary * 6)
                # Calculate arrear salary: increment_amount * 3
                arrear_salary = increment.increment_amount * 3

                # Calculate salary components based on the breakdown total
                total_basic = int(total_salary_for_breakdown * 0.6)  # 60% of total salary is basic
                total_house = int(total_salary_for_breakdown * 0.3)  # 30% of total salary is house rent
                total_medical = int(total_salary_for_breakdown * 0.06)  # 6% of total salary is medical allowance
                total_conveyance = int(total_salary_for_breakdown * 0.04)  # 4% of total salary is conveyance allowance
            else:
                print("NO INCREMENT BLOCK: Effective date is AFTER the period")
                # Get the increment record
                increment = increment_record
                unpaid_salary_june = increment.previous_salary
                total_salary_for_breakdown = (increment.previous_salary * 12)
                # Calculate arrear salary: increment_amount * 3
                arrear_salary = 0
                # Calculate salary components based on the breakdown total
                total_basic = int(total_salary_for_breakdown * 0.6)  # 60% of total salary is basic
                total_house = int(total_salary_for_breakdown * 0.3)  # 30% of total salary is house rent
                total_medical = int(total_salary_for_breakdown * 0.06)  # 6% of total salary is medical allowance
                total_conveyance = int(total_salary_for_breakdown * 0.04)  # 4% of total salary is conveyance allowance
        else:
            # When no increment, calculate from salary lines
            # salary_pay = sum(s.gross_salary for s in salary_lines)
            sorted_salary_lines = salary_lines.sorted(key=lambda s: s.salary_month, reverse=True)
            # Get the most recent salary record
            last_salary_record = sorted_salary_lines[0]
            # Get the gross salary from the last month
            salary_pay_one_month = last_salary_record.gross_salary
            salary_pay = int(salary_pay_one_month * 12)
            total_basic = int(salary_pay * 0.6)  # 60% of salary pay is basic
            total_house = int(salary_pay * 0.3)  # 30% of salary pay is house rent
            total_medical = int(salary_pay * 0.06)  # 6% of salary pay is medical allowance
            total_conveyance = int(salary_pay * 0.04)  # 4% of salary pay is conveyance allowance
            total_salary_for_breakdown = salary_pay
            unpaid_salary_june = salary_pay_one_month
        # 1. March 2025 advance handling (for all companies)
        march_advance = 0
        march_salary_pay = 0
        march_salary = salary_lines.filtered(
            lambda s: s.salary_month.strftime('%Y-%m') == '2025-03'
        )
        if march_salary:
            march_advance = march_salary[0].advance  # Take full advance for March 2025
            march_salary_pay = march_salary[0].salary_pay
            march_salary_pay = int(march_salary_pay) * 0.25
        march_advance_deduction = march_advance - march_salary_pay
        print("march advance", march_advance)
        print("march salary pay", march_salary_pay)
        print("march advance deduction", march_advance_deduction)
        # 2. May 2025 advance handling (only for specified companies)
        may_advance = 0
        special_companies_may = [
            'Bay Tanneries Ltd.',
            'Bay Agro Industries Ltd.',
            'Haturia Bricks Ltd.',
            'Haturia Khamarbari Ltd.',
            'Haturia Project'
        ]

        # Check if employee's company is in the special companies list
        may_salary_pay = 0
        may_advance_deduction = 0
        if self.company.name in special_companies_may:
            may_salary = salary_lines.filtered(
                lambda s: s.salary_month.strftime('%Y-%m') == '2025-05'
            )
            if may_salary:
                may_advance = may_salary[0].advance  # Take full advance for May 2025
                may_salary_pay = may_salary[0].salary_pay * 0.75  # Get the first record for March 2025
            may_advance_deduction = may_advance - may_salary_pay
        print("may advance", may_advance)
        print("may salary pay", may_salary_pay)
        print("may advance deduction", may_advance_deduction)
        total_tds = sum(s.tds for s in salary_lines)
        total_advance = sum(s.advance for s in salary_lines)
        print("total advance", total_advance)
        final_advance = 0
        if march_advance_deduction > 0 or may_advance_deduction > 0:
            final_advance = total_advance - may_salary_pay - march_salary_pay
        if final_advance < 0:
            final_advance = 0  # Ensure final advance is not negative
        total_bonus = sum(b.festival_bonus for b in bonus_lines)
        # salary_pay = sum(s.salary_pay for s in salary_lines)
        # total_basic = int(salary_pay * 0.6) # Assuming 60% of salary pay is basic
        # total_house = int(salary_pay * 0.3)  # Assuming 30% of salary pay is house rent
        # total_medical = int(salary_pay * 0.06)  # Assuming 6% of salary pay is medical allowance
        # total_conveyance = int(salary_pay * 0.04)  # Assuming 4% of salary pay is conveyance allowance
        total_meal = sum(s.lunch_contribution for s in salary_lines)
        total_meal = int(total_meal)
        total_salary = int(total_salary_for_breakdown + total_bonus)
        net_salary = total_salary - total_tds - total_meal - final_advance - unpaid_salary_june - arrear_salary
        net_salary = int(net_salary)
        net_amount_in_words = num_to_indian_words.num_to_indian_words(net_salary)
        total_salary_amount_in_words = num_to_indian_words.num_to_indian_words(total_salary)
        total_tds_amount_in_words = num_to_indian_words.num_to_indian_words(total_tds)
        total_deduction = total_tds + total_meal
        total_deduction_in_words = num_to_indian_words.num_to_indian_words(total_deduction)
        format_number_with_commas = self.env['bank.forward']
        report_data = {
            'reference': self.reference,
            'joining_date': self.employee.initial_employment_date.strftime('%B-%Y') if self.employee.initial_employment_date else '',
            'employee_name': self.employee.name,
            'employee_designation': self.employee.job_id.name,
            'employee_department': self.employee.department_id.name,
            'employee_tin': self.employee.tax_id or '',
            'company_name': self.company.name,
            'date_from': self.date_from.strftime('%B-%Y'),
            'date_to': self.date_to.strftime('%B-%Y'),
            'print_date': self.date.strftime('%d-%m-%Y'),
            'signatory': self.signatory.name,
            'signatory_designation': self.signatory.job_id.name,
            'signatory_company': self.signatory.company_id.name,
            'signatory_email': self.signatory.work_email or '',
            'total_salary_amount_in_words': total_salary_amount_in_words,
            'unpaid_salary_june': format_number_with_commas.format_number_with_commas(unpaid_salary_june),
            'arrear_salary': format_number_with_commas.format_number_with_commas(arrear_salary),
            'net_amount_in_words': net_amount_in_words,
            'total_tds_amount_in_words': total_tds_amount_in_words,
            'tds_bank_account': self.company.tax_pay_bank_name or '',
            'total_tds': total_tds,
            'total_meal': total_meal,
            'final_advance': final_advance,
            'total_deduction_in_words': total_deduction_in_words,
            'company_address': self.company.street or '',
            'company_address2': self.company.street2 or '',
            'company_country': self.company.country_id.name or '',
            'company_website': self.company.website or '',
            'company_phone_numbers': self.company.company_phone_numbers or '',
            'company_registered_address': self.company.registered_address or '',
            'company_registered_name': self.company.company_registered_name or '',
            'amounts': {
                'basic': format_number_with_commas.format_number_with_commas(total_basic),
                'house': format_number_with_commas.format_number_with_commas(total_house),
                'medical': format_number_with_commas.format_number_with_commas(total_medical),
                'conveyance': format_number_with_commas.format_number_with_commas(total_conveyance),
                'bonus': format_number_with_commas.format_number_with_commas(total_bonus),
                'total': format_number_with_commas.format_number_with_commas(total_salary),
                'unpaid_salary_june': format_number_with_commas.format_number_with_commas(unpaid_salary_june),
                'arrear_salary': format_number_with_commas.format_number_with_commas(arrear_salary),
                'tds': format_number_with_commas.format_number_with_commas(total_tds),
                'meal': format_number_with_commas.format_number_with_commas(total_meal),
                'net': format_number_with_commas.format_number_with_commas(net_salary),
                'final_advance': format_number_with_commas.format_number_with_commas(final_advance),
            }
        }
        print("report data", report_data)
        return self.env.ref('corporate_hr_reports.action_employee_tds_certificate_report').report_action(self,data={'report_datas': report_data, 'net_in_words': net_amount_in_words,})
