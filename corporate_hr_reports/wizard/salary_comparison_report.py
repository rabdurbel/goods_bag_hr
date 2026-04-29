import base64

from odoo import fields, models, api
from collections import defaultdict
from odoo.exceptions import UserError
from datetime import datetime
from calendar import month_name
import io
import xlsxwriter


class SalaryComparisonWizard(models.TransientModel):
    _name = 'salary.comparison.wizard'
    _description = 'Salary Comparison Wizard'

    month_one = fields.Date(string="First Month", required=True)
    month_two = fields.Date(string="Second Month", required=True)
    month_one_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month One", required=True)
    month_two_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                           string="Month two", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    @api.onchange('month_one_selection', 'year')
    def _onchange_month_one_name(self):
        if self.month_one_selection and self.year:
            month_index = int(self.month_one_selection)  # Convert selected month index to integer
            self.month_one = f"{self.year}-{month_index:02d}-01"  # Set the first date of the selected month

    @api.onchange('month_two_selection', 'year')
    def _onchange_month_two_name(self):
        if self.month_two_selection and self.year:
            month_index = int(self.month_two_selection)  # Convert selected month index to integer
            self.month_two = f"{self.year}-{month_index:02d}-01"  # Set the first date of the selected month


    def get_monthly_salary_summary(self, month_one, month_two):
        # Fetch records for the selected months
        salary_details = self.env['salary.details'].search([
            ('salary_month', 'in', [month_one, month_two]),
            ('salary_held_up', 'in', ['approved', 'held-up-approved', 'held-up']),
            ('state', 'in', ['confirm', 'hr', 'accounce', 'finance', 'm_approved'])  # Only approved statuses
        ])

        # Initialize data structure to store the results company-wise
        company_wise_summary = defaultdict(lambda: {
            'month_one': {
                'human_resources': 0,
                'gross_salary': 0.0,
                'bank_salary': 0.0,
                'cash_salary': 0.0,
                'total_net_pay': 0.0
            },
            'month_two': {
                'human_resources': 0,
                'gross_salary': 0.0,
                'bank_salary': 0.0,
                'cash_salary': 0.0,
                'total_net_pay': 0.0
            }
        })

        # Process each record
        for record in salary_details:
            company = record.company
            month_key = 'month_one' if record.salary_month == month_one else 'month_two'

            # Increment counts and totals
            company_wise_summary[company][month_key]['human_resources'] += 1
            company_wise_summary[company][month_key]['gross_salary'] += record.gross_salary
            company_wise_summary[company][month_key]['total_net_pay'] += record.net_pay_without_increment

            # Get the employee's contract and salary option (bank or cash)
            employee_contract = record.employee.contract_id
            salary_option = employee_contract.salary_option if employee_contract else None

            # Assuming 'salary_option' tells us whether it's bank or cash salary
            if salary_option == 'bank':
                company_wise_summary[company][month_key]['bank_salary'] += record.salary_pay
            elif salary_option == 'cash':
                company_wise_summary[company][month_key]['cash_salary'] += record.salary_pay

        # Format the results for readability
        results = []
        index = 1
        for company, data in company_wise_summary.items():
            results.append({
                'sl': index,
                'company_name': company.name,
                'month_one_summary': data['month_one'],
                'month_two_summary': data['month_two']
            })
            index += 1
        return results

    def salary_comparison_report(self):
        month_one_str = datetime.strptime(str(self.month_one), '%Y-%m-%d').strftime('%B %Y')
        month_two_str = datetime.strptime(str(self.month_two), '%Y-%m-%d').strftime('%B %Y')
        summary = self.get_monthly_salary_summary(self.month_one, self.month_two)
        print("summary ", summary)
        if not summary:
            raise UserError("No data found for the selected months.")
            # Render the template and pass the summary data
        return self.env.ref('corporate_hr_reports.action_salary_comparison_report').report_action(self, data={'summary': summary, 'month_one': month_one_str, 'month_two': month_two_str,
                                                                                                              'current_datetime': datetime.now().strftime('%d-%m-%Y %H:%M:%S'),})

    def generate_salary_comparison_report(self):
        # Create a stream to write the Excel file in memory
        output = io.BytesIO()

        # Create an Excel workbook using xlsxwriter
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet('Salary Comparison')

        # Define formats
        bold_format = workbook.add_format({'bold': True})
        center_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True, 'size': 14})
        border_format = workbook.add_format({'border': 1})
        combined_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter'})

        # Set column widths for better readability
        worksheet.set_column('A:N', 20)
        worksheet.merge_range('A1:N1', 'Salary Comparison Report', center_format)
        # Write the header row
        # Write the month headers
        worksheet.merge_range('A2:G2', self.month_one.strftime('%B %Y'), combined_format)
        worksheet.merge_range('H2:N2', self.month_two.strftime('%B %Y'), combined_format)

        # Write second row with column titles
        worksheet.write('A3', 'Sl', bold_format)
        worksheet.write('B3', 'Company Name', bold_format)
        worksheet.write('C3', 'No. of Human Resources', bold_format)
        worksheet.write('D3', 'Gross Salary', bold_format)
        worksheet.write('E3', 'Bank Salary', bold_format)
        worksheet.write('F3', 'Cash Salary', bold_format)
        worksheet.write('G3', 'Total', bold_format)

        worksheet.write('H3', 'Company Name', bold_format)
        worksheet.write('I3', 'No. of Human Resources', bold_format)
        worksheet.write('J3', 'Gross Salary', bold_format)
        worksheet.write('K3', 'Bank Salary', bold_format)
        worksheet.write('L3', 'Cash Salary', bold_format)
        worksheet.write('M3', 'Total', bold_format)

        # Write the data rows
        row = 3
        summary_data = self.get_monthly_salary_summary(self.month_one, self.month_two)
        for data in summary_data:
            worksheet.write(row, 0, data['sl'], border_format)
            worksheet.write(row, 1, data['company_name'], border_format)
            worksheet.write(row, 2, data['month_one_summary']['human_resources'], border_format)
            worksheet.write(row, 3, data['month_one_summary']['gross_salary'], border_format)
            worksheet.write(row, 4, data['month_one_summary']['bank_salary'], border_format)
            worksheet.write(row, 5, data['month_one_summary']['cash_salary'], border_format)
            worksheet.write(row, 6, data['month_one_summary']['total_net_pay'], border_format)

            worksheet.write(row, 7, data['company_name'], border_format)
            worksheet.write(row, 8, data['month_two_summary']['human_resources'], border_format)
            worksheet.write(row, 9, data['month_two_summary']['gross_salary'], border_format)
            worksheet.write(row, 10, data['month_two_summary']['bank_salary'], border_format)
            worksheet.write(row, 11, data['month_two_summary']['cash_salary'], border_format)
            worksheet.write(row, 12, data['month_two_summary']['total_net_pay'], border_format)
            row += 1
        # Close the workbook to save it to the binary field
        workbook.close()
        # Set the Excel file and filename
        report_data = output.getvalue()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        # self.file_name = f"Salary_Comparison_{self.year}.xlsx"
        self.file_name = f"Salary_Comparison_{self.month_one.strftime('%B_%Y')}_vs_{self.month_two.strftime('%B_%Y')}.xlsx"
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'salary.comparison.wizard',
            'target': 'new',
            'res_id': self.id
        }


