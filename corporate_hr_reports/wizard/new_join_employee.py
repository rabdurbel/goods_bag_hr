from odoo import fields, api, models, _
from odoo.exceptions import UserError
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from io import BytesIO
import base64

class NewJoinEmployee(models.TransientModel):
    _name = 'new.join.employee.wizard'
    _description = 'New join employee report'

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    company = fields.Many2one('res.company', string="Company", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def generate_new_join_report(self):
        if self.date_from > self.date_to:
            raise UserError("The 'Date From' cannot be after the 'Date To'.")
        # Fetch employees in the selected company
        employees = self.env['hr.employee'].search([
            '|', ('work_location_company', '=', False),
            ('work_location_company', '=', self.company.id),
            ('company_id', '=', self.company.id),
            ('contract_ids.state', '=', 'open'),
            ('initial_employment_date', '>=', self.date_from),
            ('initial_employment_date', '<=', self.date_to),
        ])
        # Prepare report data
        print("em", employees)
        report_data = []
        for employee in employees:
            report_data.append({
                'name': employee.name,
                'designation': employee.job_title or _('N/A'),
                'join_date': employee.initial_employment_date.strftime('%d-%m-%Y') or _('N/A'),
                'section': employee.department_id.name or _('N/A'),
            })
        # Generate Excel file
        file_data = self._generate_excel(report_data)
        self.excel_file = base64.b64encode(file_data)
        self.file_name = f"New_join_employee_{self.date_from}_{self.date_to}.xlsx"
        print("report data", report_data)
        return {
            'name': 'New Join Report',
            'view_mode': 'form',
            'res_id': self.id,
            'res_model': 'new.join.employee.wizard',
            'view_type': 'form',
            'type': 'ir.actions.act_window',
            'target': 'new',
            "report_data": report_data,
        }

    def _generate_excel(self, report_data):
        # Create a new workbook and select the active worksheet
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = 'New Join Report'

        # Set column widths
        worksheet.column_dimensions['A'].width = 20
        worksheet.column_dimensions['B'].width = 20
        worksheet.column_dimensions['C'].width = 20
        worksheet.column_dimensions['D'].width = 20

        # Define styles for the header
        title_font = Font(bold=True, size=14)
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        border_style = Side(style="thin")
        header_border = Border(left=border_style, right=border_style, top=border_style, bottom=border_style)

        # Merge cells for the title
        worksheet.merge_cells('A1:D1')
        title_cell = worksheet['A1']
        title_cell.value = self.company.name
        title_cell.font = title_font
        title_cell.alignment = header_alignment

        worksheet.merge_cells('A2:D2')
        subtitle_cell = worksheet['A2']
        subtitle_cell.value = "New Join Report"
        subtitle_cell.font = title_font
        subtitle_cell.alignment = header_alignment

        # Write the header row
        headers = ['Employee Name', 'Designation', 'Joining Date', 'Department']
        for col_num, header in enumerate(headers, 1):
            cell = worksheet.cell(row=4, column=col_num, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = header_border

        # Write data rows
        row_num = 5
        for data in report_data:
            worksheet.cell(row=row_num, column=1, value=data['name'])
            worksheet.cell(row=row_num, column=2, value=data['designation'])
            worksheet.cell(row=row_num, column=3, value=data['join_date'])
            worksheet.cell(row=row_num, column=4, value=data['section'])
            row_num += 1

        # Save the workbook to a binary stream
        output = BytesIO()
        workbook.save(output)
        output.seek(0)
        return output.read()