from email.policy import default

from odoo import models, api, fields
from num2words import num2words
from io import BytesIO
import base64
import xlwt
from calendar import month_name
from calendar import monthrange
from datetime import datetime
from odoo.exceptions import ValidationError


class FactoryBankForward(models.TransientModel):
    _name = 'factory.bank.forward'
    _description = "Bank Forwarding"

    date = fields.Date(string="Date", required=True)
    salary_date_from = fields.Date(string="Salary Date From", required=True)
    salary_date_to = fields.Date(string="Salary Date To", required=True)
    company = fields.Many2one('res.company', string="Company", required=True)
    reference = fields.Char(default="BG/HO/HRA/1032/SAL/24/05", string="REF")
    subject = fields.Char(default="Salary disbursement for the month of ", string="Subject", required=True)
    sender_designation = fields.Char(string="Sender Designation", default="The Manager")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)

    # for held-up approved salary
    heldup = fields.Boolean(string="Held-Up", default=False)
    employees = fields.Many2many('hr.employee', string="Employees")
    include_bonus = fields.Boolean(string="Bonus ?", default=False)
    cash_forwarding = fields.Boolean(string="Cash List", default=False)

    @api.onchange('heldup', 'salary_date_from', 'salary_date_to', 'company')
    def _onchange_heldup(self):
        if self.heldup and self.salary_date_from and self.salary_date_to and self.company:
            # Get employees with salary_held_up = 'held-up-approved' and state = 'm_approved' within the date range
            salary_details = self.env['salary.details'].search([
                ('salary_month', '>=', self.salary_date_from),
                ('salary_month', '<=', self.salary_date_to),
                ('company', '=', self.company.id),
                ('salary_held_up', '=', 'held-up-approved'),
                ('state', '=', 'm_approved')
            ])
            # Filter the employees based on the matching salary details
            employee_ids = salary_details.mapped('employee.id')
            self.employees = [(6, 0, employee_ids)]
        else:
            self.employees = [(5, 0, 0)]  # Reset employees if heldup is False or criteria aren't met

    @api.onchange('month_selection', 'year')
    def _onchange_month_year(self):
        if self.month_selection and self.year:
            month_index = int(self.month_selection)
            # Calculate date_from and date_to based on selected month and year
            _, last_day = monthrange(int(self.year), month_index)
            self.salary_date_from = f"{self.year}-{month_index:02d}-01"
            self.salary_date_to = f"{self.year}-{month_index:02d}-{last_day}"

    def num_to_indian_words(self, number):
        words = num2words(number, lang='en_IN')
        words = words.replace(',', '')  # Remove any commas
        # Replace "and" with space if necessary
        words = words.replace(' and', '')
        words = ' '.join(word.capitalize() for word in words.split())
        words += ' Taka Only'
        return words

    def format_number_with_commas(self, num):
        num_str = str(int(num))  # Convert number to string
        length = len(num_str)  # Get the length of the string representation of the number
        if length <= 3:
            return num_str  # If the number is 3 digits or less, no need for commas
        last_three = num_str[-3:]  # Get the last three digits
        print("Last three digits:", last_three)
        rest_number = num_str[:-3]  # Get the rest of the number without the last three digits
        print("rest_number ", rest_number)
        formatted_rest = []
        for i in range(len(rest_number) - 1, -1, -2):
            if i - 1 >= 0:
                formatted_rest.insert(0, rest_number[i - 1:i + 1])
            else:
                formatted_rest.insert(0, rest_number[i])
        formatted_number = ','.join(formatted_rest)  # Join all segments with commas
        formatted_number += ',' + last_three  # Add the last three digits at the end
        return formatted_number

    def action_cash_salary(self):
        """Get employees with 'cash' salary option and calculate total cash salary."""
        cash_salary_data = []
        total_cash_amount = 0.0
        if not self.cash_forwarding:
            raise ValidationError("Please Select Cash List option to print Cash Salary ")
        salary_details = self.env['factory.salary.details'].search([
            ('company', '=', self.company.id),
            ('salary_month', '>=', self.salary_date_from),
            ('salary_month', '<=', self.salary_date_to),
            ('salary_held_up', '=', 'held-up-approved' if self.heldup else 'approved'),
            ('net_pay_without_increment', '>', 0),
        ])

        for record in salary_details:
            if any(contract.salary_option == 'cash' and contract.state == 'open' for contract in
                   record.employee.contract_id):
                cash_data = {
                    'employee_id': record.employee.employee_id_serial,
                    'employee_name': record.employee.name,
                    'department': record.employee.department_id.name,
                    'amount': self.format_number_with_commas(record.net_pay_without_increment),
                }
                total_cash_amount += record.net_pay_without_increment
                cash_salary_data.append(cash_data)
        print("cash_salary_data ", cash_salary_data)
        return cash_salary_data, total_cash_amount

    def generate_cash_salary_report(self):
        cash_salary_data, total_cash_amount = self.action_cash_salary()
        report = self.env.ref('corporate_hr_reports.action_cash_salary_report_factory')
        street = self.company.street
        street2 = self.company.street2
        city = self.company.city
        country = self.company.country_id.name
        company_address = f"{street}, {street2}, {city}, {country}"
        month_number = int(self.month_selection)
        month_name_full = month_name[month_number]
        salary_month = f"{month_name_full}-{self.year}"  # Format: November-2024
        # Call the report action
        return report.report_action(self, data={'cash_salary_data': cash_salary_data, 'total_cash_amount': total_cash_amount,
                                                'company_name': self.company.name,
                                                'company_address': company_address,
                                                'salary_month': salary_month
                                                })

    def bank_forwarding(self):
        report_data = []
        total_amount = 0.0
        # If include_bonus is true, fetch bonus details only
        if self.include_bonus:
            bonus_details = self.env['hr.factory.festival.bonus'].search([
                ('company', '=', self.company.id),
                ('festival_date', '>=', self.salary_date_from),
                ('festival_date', '<=', self.salary_date_to),
            ])

            # Process bonus details
            for i, bonus_record in enumerate(bonus_details, start=1):
                if any(contract.salary_option == 'bank' and contract.state == 'open' for contract in
                       bonus_record.employee.contract_id):
                    data = {
                        'sl': i,
                        'employee_name': bonus_record.employee.name,
                        'account_number': bonus_record.employee.s_bank_account_no,
                        'amount': bonus_record.festival_bonus
                    }
                    total_amount += bonus_record.festival_bonus
                    report_data.append(data)
        else:
            if self.heldup:
                salary_details = self.env['factory.salary.details'].search([
                    ('company', '=', self.company.id),
                    ('salary_month', '>=', self.salary_date_from),
                    ('salary_month', '<=', self.salary_date_to),
                    ('salary_held_up', '=', 'held-up-approved'),  # Use the held-up status
                    ('net_pay_without_increment', '>', 0),
                ])
            else:
                salary_details = self.env['factory.salary.details'].search([
                    ('company', '=', self.company.id),
                    ('salary_month', '>=', self.salary_date_from),
                    ('salary_month', '<=', self.salary_date_to),
                    ('salary_held_up', '=', 'approved'),
                    ('net_pay_without_increment', '>', 0),
                    # ('state', '=', 'm_approved')
                ])

            for i, record in enumerate(salary_details, start=1):
                amount_formatted = self.format_number_with_commas(record.net_pay_without_increment)
                if self.heldup:
                    if record.employee in self.employees:
                        if any(contract.salary_option == 'bank' and contract.state == 'open' for contract in
                               record.employee.contract_id):
                            data = {
                                'sl': i,
                                'employee_name': record.employee.name,
                                'account_number': record.employee.s_bank_account_no,
                                'amount': amount_formatted
                            }
                            total_amount += record.net_pay_without_increment
                            report_data.append(data)
                    else:
                        raise ValidationError("These Employees are not in held-up-approved. Wrong data selected")
                else:
                    if any(contract.salary_option == 'bank' and contract.state == 'open' for contract in
                           record.employee.contract_id):
                        data = {
                            'sl': i,
                            'employee_name': record.employee.name,
                            'account_number': record.employee.s_bank_account_no,
                            'amount': amount_formatted
                        }
                        total_amount += record.net_pay_without_increment
                        report_data.append(data)
        # Format total_amount with commas as thousands separators
        total_amount_formatted = self.format_number_with_commas(total_amount)
        amount_in_words = self.num_to_indian_words(total_amount)
        report_datas = {
            'date': self.date.strftime('%B %d, %Y'),
            'company': self.company,
            'account_name': self.company.account_name,
            'account_number': self.company.account_number,
            'reference': self.reference,
            'subject': self.subject,
            'sender_designation': self.sender_designation,
            'bank_name': self.company.bank_name,
            'branch': self.company.bank_branch,
            'address': self.company.bank_address,
            'total_amount': total_amount_formatted,
            'report_data': report_data,
            'amount_in_words': amount_in_words,
            'forward_signatory_designation_one': self.company.forward_signatory_designation_one,
            'forward_signatory_designation_two': self.company.forward_signatory_designation_two,
            'signatory': self.company.forward_signatory_one.signature,
            'signatory_two': self.company.forward_signatory_two.signature,
            'forward_signatory_designation_one_name': self.company.forward_signatory_designation_one_name,
            'forward_signatory_designation_two_name': self.company.forward_signatory_designation_two_name,
        }
        print("report_datas ", report_datas)
        return self.env.ref('corporate_hr_reports.action_bank_forwarding_report_factory').report_action(self, data={
            'report_datas': report_datas})

    def bank_forwarding_excel(self):
        report_data = []
        total_amount = 0.0
        # If include_bonus is true, fetch bonus details only
        if self.include_bonus:
            bonus_details = self.env['hr.factory.festival.bonus'].search([
                ('company', '=', self.company.id),
                ('festival_date', '>=', self.salary_date_from),
                ('festival_date', '<=', self.salary_date_to),
            ])

            # Process bonus details
            for i, bonus_record in enumerate(bonus_details, start=1):
                if any(contract.salary_option == 'bank' and contract.state == 'open' for contract in
                       bonus_record.employee.contract_id):
                    data = {
                        'sl': i,
                        'employee_name': bonus_record.employee.name,
                        'account_number': bonus_record.employee.s_bank_account_no,
                        'amount': bonus_record.festival_bonus
                    }
                    total_amount += bonus_record.festival_bonus
                    report_data.append(data)
        else:
            if self.heldup:
                salary_details = self.env['factory.salary.details'].search([
                    ('company', '=', self.company.id),
                    ('salary_month', '>=', self.salary_date_from),
                    ('salary_month', '<=', self.salary_date_to),
                    ('salary_held_up', '=', 'held-up-approved'),  # Use the held-up status
                    ('net_pay_without_increment', '>', 0),
                    # ('state', '=', 'm_approved')
                ])
            else:
                salary_details = self.env['factory.salary.details'].search([
                    ('company', '=', self.company.id),
                    ('salary_month', '>=', self.salary_date_from),
                    ('salary_month', '<=', self.salary_date_to),
                    ('salary_held_up', '=', 'approved'),
                    ('net_pay_without_increment', '>=', 0),
                    # ('state', '=', 'm_approved')
                ])

            for i, record in enumerate(salary_details, start=1):
                if self.heldup:
                    if record.employee in self.employees:
                        if any(contract.salary_option == 'bank' and contract.state == 'open' for contract in
                               record.employee.contract_id):
                            data = {
                                'sl': i,
                                'employee_name': record.employee.name,
                                'account_number': record.employee.s_bank_account_no,
                                # 'amount': record.consolidated,
                                'amount': record.net_pay_without_increment
                            }
                            total_amount += record.net_pay_without_increment
                            report_data.append(data)
                    else:
                        raise ValidationError("These Employees are not in held-up-approved. Wrong data selected")
                else:
                    # Check if any contract for the employee has salary_option set to 'bank' and state = 'open'
                    if any(contract.salary_option == 'bank' and contract.state == 'open' for contract in
                           record.employee.contract_id):
                        data = {
                            'sl': i,
                            'employee_name': record.employee.name,
                            'account_number': record.employee.s_bank_account_no,
                            # 'amount': record.consolidated,
                            'amount': record.net_pay_without_increment
                        }
                        total_amount += record.net_pay_without_increment
                        report_data.append(data)
        amount_in_words = self.num_to_indian_words(total_amount)
        report_datas = {
            'date': self.date.strftime('%B %d, %Y'),
            'company': self.company,
            'account_name': self.company.account_name,
            'account_number': self.company.account_number,
            'reference': self.reference,
            'subject': self.subject,
            'sender_designation': self.sender_designation,
            'bank_name': self.company.bank_name,
            'branch': self.company.bank_branch,
            'address': self.company.bank_address,
            'total_amount': total_amount,
            'report_data': report_data,
            'amount_in_words': amount_in_words,
            'forward_signatory_designation_one': self.company.forward_signatory_designation_one,
            'forward_signatory_designation_two': self.company.forward_signatory_designation_two,
            'signatory': self.company.forward_signatory_one.signature,
            'signatory_two': self.company.forward_signatory_two.signature,
            'forward_signatory_designation_one_name': self.company.forward_signatory_designation_one_name,
            'forward_signatory_designation_two_name': self.company.forward_signatory_designation_two_name,
        }
        return report_datas

    def _excel_bank_forwardinge_report(self, data, worksheet, workbook):
        # Setting up the header format
        header_format = xlwt.easyxf('font: bold on; align: vert centre, horiz center;')
        text_center = xlwt.easyxf('align: vert centre, horiz center;')
        text_left = xlwt.easyxf('align: vert centre, horiz left;')
        # Writing the introductory information
        intro_data = [
            f"Ref: {data['reference']}",
            f"Date: {data['date']}",
            f"{data['sender_designation']}",
            f"{data['bank_name']}",
            f"{data['branch']}",
            f"{data['address']}",
            f"Subject: {data['subject']}",
            "Dear Sir,",
            f"Please transfer TK {data['total_amount']} (Taka In word:{data['amount_in_words']})",
            f"to our following employee bank accounts by debiting our Account No: {data['account_number']}",
            f"in the name of {data['account_name']}  maintained with you.",
            "",
            "For better clarification we have provided you the soft copy of the data through e-mail from id number: zarobin.hohra@baygroupco.com",
            "sender name: Zubaer Ahmed and affirm you the soft copy of data is true and exact with hard copy of data submitted to you",
            "For any deviation with soft copy and hard we will be held responsible.",
            "For any query please contact with Zubaer Ahmed; Mobile: 01799980184."
        ]
        merged_row_span = len(intro_data)
        worksheet.write_merge(0, merged_row_span - 1, 0, 3, "\n".join(intro_data), text_left)
        worksheet.row(0).height_mismatch = True
        worksheet.row(0).height = 256 * 5
        start_row = merged_row_span + 1
        # Writing the header
        headers = ['SL', 'Employee Name', 'Account Number', 'Amount']
        for col_num, header in enumerate(headers):
            worksheet.write(start_row, col_num, header, header_format)
        row_num = start_row
        # Writing the data
        for row_num, row_data in enumerate(data['report_data'], start=start_row + 1):
            worksheet.write(row_num, 0, row_data['sl'], text_center)
            worksheet.write(row_num, 1, row_data['employee_name'], text_center)
            worksheet.write(row_num, 2, row_data['account_number'], text_center)
            worksheet.write(row_num, 3, row_data['amount'], text_center)
        # row_num = start_row
        row_num += 1
        worksheet.write_merge(row_num, row_num, 1, 2, 'Total')
        worksheet.write(row_num, 3, data['total_amount'], text_center)

        row_num += 1
        worksheet.write_merge(row_num, row_num, 1, 2, 'Amount in Words')
        worksheet.write(row_num, 3, data['amount_in_words'], text_center)

    def action_bank_forwarding_excel_report(self):
        filename = 'bank_forwarding.xls'
        file_data = BytesIO()
        workbook = xlwt.Workbook()
        worksheet = workbook.add_sheet('Bank Forwarding')

        # Fetching the data to be written into the Excel file
        data = self.bank_forwarding_excel()
        self._excel_bank_forwardinge_report(data, worksheet, workbook)
        # Save the workbook data into BytesIO object
        workbook.save(file_data)
        file_data.seek(0)

        # Encode the data into base64 for Odoo file upload
        file_base64 = base64.b64encode(file_data.read())
        self.excel_file = file_base64
        self.file_name = filename
        return {
            'name': 'Bank Forwarding',
            'view_mode': 'form',
            'res_id': self.id,
            'res_model': 'factory.bank.forward',
            'view_type': 'form',
            'type': 'ir.actions.act_window',
            'target': 'new',
        }
