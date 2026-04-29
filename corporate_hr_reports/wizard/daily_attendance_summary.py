from odoo import fields, models
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from io import BytesIO
import base64
from datetime import datetime, timedelta


class DailyAttendance(models.TransientModel):
    _name = "daily.attendance.summary.wizard"
    _description = "by this we can see daily attendance summary"

    date = fields.Date(string="Date From")
    company = fields.Many2one('res.company', string="Company", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def daily_attendance_summary_generate(self):
        # data fetch
        employees = self.env['hr.employee'].search([('company_id', '=', self.company.id), ('contract_ids.state', '=', 'open')])
        departments = self.env['hr.department'].search([('company_id', '=', self.company.id)])
        attendances = self.env['hr.attendance'].search([('check_in', '>=', self.date),
                                                        ('check_in', '<=', self.date + timedelta(days=1)),
                                                        ('employee_id.company_id', '=', self.company.id)])
        print("atendance", attendances, len(attendances))
        leaves = self.env['hr.leave'].search([('request_date_from', '=', self.date),
                                              ('request_date_to', '>=', self.date)])
        department_employees = {}
        department_present_employees = {}
        department_absent_employees = {}
        department_leave_count = {}
        # Count employees for each department
        for department in departments:
            department_employees[department.name] = 0
            department_present_employees[department.name] = 0
        # Count employees and present employees for each department
        for employee in employees:
            if employee.department_id.name in department_employees:
                department_employees[employee.department_id.name] += 1
        print("department_employees", department_employees)
        # Count present employees for each department
        for attendance in attendances:
            if attendance.check_in:
                employee = attendance.employee_id
                if employee.department_id.name in department_present_employees:
                    department_present_employees[employee.department_id.name] += 1
        print("department_present_employees", department_present_employees)
        # Calculate absent employees for each department
        for department, total_employees in department_employees.items():
            total_present_employees = department_present_employees.get(department, 0)
            total_absent_employees = total_employees - total_present_employees
            department_absent_employees[department] = total_absent_employees
        print("department_absent_employees", department_absent_employees)
        # Count leaves for each department
        for leave in leaves:
            department_name = leave.department_id.name
            if department_name not in department_leave_count:
                department_leave_count[department_name] = 0
            department_leave_count[department_name] += 1
        print("department_leave_count", department_leave_count)
        # Print department-wise total employees, present employees, absent employees, and leave count
        for department, total_employees in department_employees.items():
            total_present_employees = department_present_employees.get(department, 0)
            total_absent_employees = department_absent_employees.get(department, 0)
            total_leave_count = department_leave_count.get(department, 0)
            print(f"{department} department, total employees: {total_employees}, present employees: {total_present_employees}, absent employees: {total_absent_employees},  leave count: {total_leave_count}")

        # ===============Create a new workbook and sheet========================
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Daily Attendance Summary Report"

        # Define cell styles
        company_format = Font(size=14, bold=True)
        address_format = Alignment(horizontal="center", vertical="center")
        border_style = Border(left=Side(style="thin"), right=Side(style="thin"), top=Side(style="thin"),
                              bottom=Side(style="thin"))
        header_fill = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
        header_font = Font(bold=True)

        # Get the active company information
        active_company = self.company
        company_name = active_company.name
        street = active_company.street
        street2 = active_company.street2
        city = active_company.city
        # state = active_company.state_id.name
        country = active_company.country_id.name
        # Build the company address
        company_address = f"{street}, {street2}, {city}, {country}"

        # Merge the cells for company name and address
        company_name_cell = sheet.cell(row=1, column=1, value=company_name)
        company_name_cell.font = company_format
        company_name_cell.alignment = Alignment(horizontal="center")
        company_name_cell.alignment = address_format
        company_name_cell.border = border_style
        sheet.merge_cells('A1:E1')

        company_address_cell = sheet.cell(row=2, column=1, value=company_address)
        company_address_cell.alignment = address_format
        company_address_cell.alignment = Alignment(horizontal="center")
        company_address_cell.border = border_style
        sheet.merge_cells('A2:E2')

        # Set row heights for company name and address
        sheet.row_dimensions[1].height = 22
        sheet.row_dimensions[2].height = 18

        # Attendance row
        attendance_date = self.date.strftime("%d-%m-%Y")
        attendance_summary = f"Attendance Summary On : {attendance_date}"
        attendance_summary_cell = sheet.cell(row=3, column=1, value=attendance_summary)
        attendance_summary_cell.alignment = address_format
        attendance_summary_cell.border = border_style
        attendance_summary_cell.alignment = Alignment(horizontal="center")
        sheet.merge_cells('A3:E3')
        # Set row height for attendance date
        sheet.row_dimensions[3].height = 18

        # Define headers
        headers = ["Department", "Total Employee", "Total Present", "Total Leave", "Total Absent"]

        # Write headers with styles
        for col, header in enumerate(headers, start=1):
            header_cell = sheet.cell(row=4, column=col, value=header)
            header_cell.fill = header_fill
            header_cell.font = header_font
            header_cell.border = border_style

        # Set column widths
        column_widths = [30, 15, 15, 15, 15, 15]
        for col, width in enumerate(column_widths, start=1):
            sheet.column_dimensions[chr(64 + col)].width = width

        # Write data rows
        for row_idx, (department, total_employees) in enumerate(department_employees.items(), start=5):
            total_present_employees = department_present_employees.get(department, 0)
            total_leave_count = department_leave_count.get(department, 0)
            total_absent_employees = total_employees - total_present_employees
            sheet.cell(row=row_idx, column=1, value=department).border = border_style
            sheet.cell(row=row_idx, column=2, value=total_employees).border = border_style
            sheet.cell(row=row_idx, column=3, value=total_present_employees).border = border_style
            sheet.cell(row=row_idx, column=4, value=total_leave_count).border = border_style
            sheet.cell(row=row_idx, column=5, value=total_absent_employees).border = border_style

        # Save the workbook to a BytesIO buffer
        output = BytesIO()
        workbook.save(output)
        report_data = output.getvalue()
        output.close()

        # Encode the report data and update the fields
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'daily_attendance_summary_report.xlsx'

        # Return the action
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'daily.attendance.summary.wizard',
            'target': 'new',
            'res_id': self.id
        }
