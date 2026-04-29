import io
import base64
from datetime import date
from odoo import models, fields, api
import xlsxwriter


class EmployeeExcelWizard(models.TransientModel):
    _name = 'employee.details.excel.wizard'
    _description = 'Employee Excel Report Wizard'

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )
    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees'
    )
    file_data = fields.Binary(string='Download Excel', readonly=True)
    file_name = fields.Char(string='File Name', readonly=True)

    def action_generate_excel(self):
        # --------------------------------
        # Get employees
        # --------------------------------
        if self.employee_ids:
            # If employee(s) selected, use them directly
            employees = self.employee_ids
        else:
            # Otherwise get all employees of the selected company
            employees = self.env['hr.employee'].search([('company_id', '=', self.company_id.id)])

        # --------------------------------
        # Create Excel
        # --------------------------------
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Employees')

        # --------------------------------
        # Formats
        # --------------------------------
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4F81BD',
            'font_color': 'white',
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })
        odd_row_format = workbook.add_format({'bg_color': '#DDEBF7', 'border': 1})
        even_row_format = workbook.add_format({'bg_color': '#FFFFFF', 'border': 1})
        center_format = workbook.add_format({'border': 1, 'align': 'center'})
        currency_format = workbook.add_format({'border': 1, 'num_format': '#,##0.00'})
        company_name_format = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center'})
        company_info_format = workbook.add_format({'italic': True, 'font_size': 11, 'align': 'center'})

        # --------------------------------
        # Company Info at the top (CENTERED)
        # --------------------------------
        total_columns = 22  # number of columns in the employee table
        sheet.merge_range(0, 0, 0, total_columns - 1, f"{self.company_id.name}", company_name_format)
        sheet.merge_range(1, 0, 1, total_columns - 1,
                          f"Address: {self.company_id.partner_id.contact_address if self.company_id.partner_id else ''}",
                          company_info_format)
        sheet.merge_range(2, 0, 2, total_columns - 1,
                          f"Phone: {self.company_id.phone or ''} | Email: {self.company_id.email or ''}",
                          company_info_format)

        start_row = 4  # Leave rows for company info

        # Columns
        columns = [
            'SL', 'Emp. ID', 'Name', 'Designation', 'Department', 'Section', 'Line',
            'Date of Joining (DOJ)', 'Service Length', 'Gross Salary', 'Confirmation Date',
            'Religion', 'Marital Status', 'Date of Birth', 'Present Address', 'Permanent Address',
            'Mobile No.', 'Blood Group', 'Account Number', 'NID/Birth', 'Gender', 'Remark'
        ]

        # Set column widths
        column_widths = [5, 15, 25, 20, 20, 15, 15, 15, 15, 15, 15, 15, 15, 15, 30, 30, 15, 12, 20, 20, 10, 20]
        for i, width in enumerate(column_widths):
            sheet.set_column(i, i, width)

        # --------------------------------
        # Write headers
        # --------------------------------
        for col_num, header in enumerate(columns):
            sheet.write(start_row, col_num, header, header_format)

        # --------------------------------
        # Write employee data
        # --------------------------------
        for row_num, emp in enumerate(employees, start=start_row + 1):
            row_format = odd_row_format if row_num % 2 == 1 else even_row_format

            doj = emp.initial_employment_date or ''
            service_length = ''
            if emp.initial_employment_date:
                delta = date.today() - emp.initial_employment_date
                service_length = f"{delta.days // 365} yrs {(delta.days % 365) // 30} mos"

            sheet.write(row_num, 0, row_num - start_row, center_format)  # SL
            sheet.write(row_num, 1, emp.employee_id_serial or '', row_format)
            sheet.write(row_num, 2, emp.name or '', row_format)
            sheet.write(row_num, 3, emp.job_id.name if emp.job_id else '', row_format)
            sheet.write(row_num, 4, emp.department_id.name if emp.department_id else '', row_format)
            sheet.write(row_num, 5, emp.section_id.name if hasattr(emp, 'section_id') and emp.section_id else '', row_format)
            sheet.write(row_num, 6, emp.line_id.name if hasattr(emp, 'line_id') and emp.line_id else '', row_format)
            sheet.write(row_num, 7, doj.strftime('%d-%m-%Y') if doj else '', center_format)
            sheet.write(row_num, 8, service_length, center_format)
            sheet.write(row_num, 9, emp.contract_id.wage if emp.contract_id else '', currency_format)
            sheet.write(row_num, 10, emp.initial_employment_date.strftime('%d-%m-%Y') if hasattr(emp,
                                                                                           'initial_employment_date') and emp.initial_employment_date else '', center_format)
            sheet.write(row_num, 11, emp.religion if hasattr(emp, 'religion') else '', row_format)
            sheet.write(row_num, 12, emp.marital if hasattr(emp, 'marital') else '', row_format)
            sheet.write(row_num, 13, emp.birthday.strftime('%d-%m-%Y') if emp.birthday else '', center_format)
            sheet.write(row_num, 14, getattr(emp, 'present_address', '') or '', row_format)
            sheet.write(row_num, 15, getattr(emp, 'p_address_id', '') or '', row_format)
            sheet.write(row_num, 16, emp.mobile_phone or '', row_format)
            sheet.write(row_num, 17, emp.blood_group if hasattr(emp, 'blood_group') else '', row_format)
            sheet.write(row_num, 18, getattr(emp, 's_bank_account_no', '') or '', row_format)
            sheet.write(row_num, 19, getattr(emp, 'nid', '') or '', row_format)
            sheet.write(row_num, 20, emp.gender if hasattr(emp, 'gender') else '', row_format)
            sheet.write(row_num, 21, '', row_format)  # Remark

        workbook.close()
        output.seek(0)

        # Save to wizard
        self.file_data = base64.b64encode(output.read())
        self.file_name = f'Employee_Report_{self.company_id.name}.xlsx'

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'employee.details.excel.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

