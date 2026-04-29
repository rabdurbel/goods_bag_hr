from odoo import fields, models
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from io import BytesIO
import base64
from datetime import datetime, timedelta


class DailyAttendanceRecap(models.TransientModel):
    _name = "daily.attendance.recap.wizard"
    _description = "by this we can see daily attendance summary for all company"

    working_date = fields.Date(string="Working Date")
    reporting_date = fields.Date(string="Reporting Date", default=fields.Date.today)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def daily_attendance_recap_generate(self):
        # Initialize a dictionary to hold the results
        report_data = {}
        grand_total = {
            'total_employees': 0,
            'total_absent': 0,
            'lwp': 0,
            'total_leave': 0,
            'total_late': 0,
            'travelling': 0,
            'total_present': 0,
            'new_joiners': 0,
            'resigned': 0,
            'total_officers': 0,
            'total_staff': 0,
            'total_workers': 0,
        }
        companies = self.env['res.company'].search([])
        for company in companies:
            # Initialize data for the company
            report_data[company.name] = {
                'total_employees': 0,
                'total_absent': 0,
                'lwp': 0,
                'total_leave': 0,
                'total_late': 0,
                'travelling': 0,
                'total_present': 0,
                'new_joiners': 0,
                'resigned': 0,
                'contact_person': '',
                'comment': '',
                'total_officers': 0,
                'total_staff': 0,
                'total_workers': 0,
            }

            # Get all employees in the company with an open contract
            employees = self.env['hr.employee'].search([
                ('company_id', '=', company.id),
                ('contract_id.state', '=', 'open')
            ])

            report_data[company.name]['total_employees'] = len(employees)
            grand_total['total_employees'] += len(employees)
            for employee in employees:
                # Identify the employee type and increment respective counters
                if employee.employee_type.name == "Officer":
                    report_data[company.name]['total_officers'] += 1
                    grand_total['total_officers'] += 1
                elif employee.employee_type.name == "Staff":
                    report_data[company.name]['total_staff'] += 1
                    grand_total['total_staff'] += 1
                elif employee.employee_type.name == "Worker":
                    report_data[company.name]['total_workers'] += 1
                    grand_total['total_workers'] += 1
                # Get attendance records for the working date
                attendance = self.env['hr.attendance'].search([
                    ('employee_id', '=', employee.id),
                    ('check_in', '>=', self.working_date),
                    ('check_in', '<', self.working_date + timedelta(days=1))
                ])

                # Total Present
                if attendance:
                    report_data[company.name]['total_present'] += 1
                    grand_total['total_present'] += 1
                    # Calculate lateness
                    for att in attendance:
                        # Check if the employee was late
                        if att.late_check_in > 0:
                            report_data[company.name]['total_late'] += 1
                            grand_total['total_late'] += 1
                else:
                    # Mark as absent if no attendance record
                    report_data[company.name]['total_absent'] += 1
                    grand_total['total_absent'] += 1
                    # Check for LWP (Leave Without Pay)
                    leave = self.env['hr.leave'].search([
                        ('employee_id', '=', employee.id),
                        ('request_date_from', '<=', self.working_date),
                        ('request_date_to', '>=', self.working_date),
                        ('state', '=', 'validate'),
                        ('holiday_status_id.name', '=', 'Leave Without Pay')
                    ])
                    if leave:
                        report_data[company.name]['lwp'] += 1
                        grand_total['lwp'] += 1
                    else:
                        # Count as leave if any leave is found
                        leave = self.env['hr.leave'].search([
                            ('employee_id', '=', employee.id),
                            ('request_date_from', '<=', self.working_date),
                            ('request_date_to', '>=', self.working_date),
                            ('state', '=', 'validate')
                        ])
                        if leave:
                            report_data[company.name]['total_leave'] += 1
                            grand_total['total_leave'] += 1

                # Calculate traveling
                travelling_line = self.env['bay_hr_employee_travelling_line'].search([
                    ('travel_date', '=', self.working_date),
                    ('travel_id.employee_id', '=', employee.id)
                ])
                if travelling_line:
                    report_data[company.name]['travelling'] += 1
                    grand_total['travelling'] += 1
                # Check if the employee joined recently
                if employee.contract_id.date_start and employee.contract_id.date_start == self.working_date:
                    report_data[company.name]['new_joiners'] += 1
                    grand_total['new_joiners'] += 1
                # Check if the employee resigned recently
                if employee.contract_id.date_end and employee.contract_id.date_end == self.working_date:
                    report_data[company.name]['resigned'] += 1
                    grand_total['resigned'] += 1
        report_data['grand_total'] = grand_total
        print("report", report_data)
        self._generate_excel(report_data)
        return {
            'name': 'Daily Attendance recap',
            'view_mode': 'form',
            'res_id': self.id,
            'res_model': 'daily.attendance.recap.wizard',
            'view_type': 'form',
            'type': 'ir.actions.act_window',
            'target': 'new',
            "report_data": report_data,
        }

    def daily_attendance_recap_pdf(self):
        datas = self.daily_attendance_recap_generate()
        report_data = datas.get('report_data', {})
        print("report data", report_data)
        return self.env.ref('corporate_hr_reports.action_daily_attendance_recap_pdf_report').report_action(self, data={
            'report_data': report_data,
            'working_date': self.working_date.strftime('%d-%m-%Y') if self.working_date else '',
            'reporting_date': self.reporting_date.strftime('%d-%m-%Y') if self.reporting_date else '',
        })


    def _generate_excel(self, report_data):
        # Create a new workbook and select the active worksheet
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = 'Daily Attendance Recap'

        # Set column widths
        worksheet.column_dimensions['A'].width = 20
        for col in range(2, 13):
            worksheet.column_dimensions[chr(64 + col)].width = 15

        # Define styles for the header
        title_font = Font(bold=True, size=14)
        date_font = Font(bold=True)
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        right_alignment = Alignment(horizontal="right", vertical="center")
        border_style = Side(style="thin")
        header_border = Border(left=border_style, right=border_style, top=border_style, bottom=border_style)

        # Merge cells for the title
        worksheet.merge_cells('A1:L1')
        title_cell = worksheet['A1']
        title_cell.value = "Bay Group"
        title_cell.font = title_font
        title_cell.alignment = header_alignment

        worksheet.merge_cells('A2:L2')
        subtitle_cell = worksheet['A2']
        subtitle_cell.value = "Daily HR & Admin Report"
        subtitle_cell.font = title_font
        subtitle_cell.alignment = header_alignment

        # Set the working date and report date in the right corner
        worksheet['K3'] = "Working Date:"
        worksheet['K3'].font = date_font
        worksheet['K3'].alignment = right_alignment

        worksheet['L3'] = self.working_date.strftime('%d-%m-%Y') if self.working_date else ''
        worksheet['L3'].font = date_font
        worksheet['L3'].alignment = right_alignment

        worksheet['K4'] = "Report Date:"
        worksheet['K4'].font = date_font
        worksheet['K4'].alignment = right_alignment

        worksheet['L4'] = self.reporting_date.strftime('%d-%m-%Y') if self.reporting_date else ''
        worksheet['L4'].font = date_font
        worksheet['L4'].alignment = right_alignment

        # Write the header row
        headers = ['Company', 'Officer', 'Staff', 'Worker', 'Total Employees', 'Total Absent', 'LWP', 'Total Leave', 'Total Late', 'Travelling',
                   'Total Present', 'New Joiners', 'Resigned', 'Contact Person', 'Comment']
        for col_num, header in enumerate(headers, 1):
            cell = worksheet.cell(row=6, column=col_num, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = header_border

        # Write data rows
        row_num = 7
        for company, data in report_data.items():
            if company == 'grand_total':
                continue
            worksheet.cell(row=row_num, column=1, value=company).border = header_border
            worksheet.cell(row=row_num, column=2, value=data['total_officers']).border = header_border
            worksheet.cell(row=row_num, column=3, value=data['total_staff']).border = header_border
            worksheet.cell(row=row_num, column=4, value=data['total_workers']).border = header_border
            worksheet.cell(row=row_num, column=5, value=data['total_employees']).border = header_border
            worksheet.cell(row=row_num, column=6, value=data['total_absent']).border = header_border
            worksheet.cell(row=row_num, column=7, value=data['lwp']).border = header_border
            worksheet.cell(row=row_num, column=8, value=data['total_leave']).border = header_border
            worksheet.cell(row=row_num, column=9, value=data['total_late']).border = header_border
            worksheet.cell(row=row_num, column=10, value=data['travelling']).border = header_border
            worksheet.cell(row=row_num, column=11, value=data['total_present']).border = header_border
            worksheet.cell(row=row_num, column=12, value=data['new_joiners']).border = header_border
            worksheet.cell(row=row_num, column=13, value=data['resigned']).border = header_border
            worksheet.cell(row=row_num, column=14, value=data.get('contact_person', '')).border = header_border
            worksheet.cell(row=row_num, column=15, value=data.get('comment', '')).border = header_border
            row_num += 1
        # Write the grand total row
        grand_total = report_data.get('grand_total', {})
        worksheet.cell(row=row_num, column=1, value='Total').border = header_border
        worksheet.cell(row=row_num, column=2, value=grand_total.get('total_officers', 0)).border = header_border
        worksheet.cell(row=row_num, column=3, value=grand_total.get('total_staff', 0)).border = header_border
        worksheet.cell(row=row_num, column=4, value=grand_total.get('total_workers', 0)).border = header_border
        worksheet.cell(row=row_num, column=5, value=grand_total.get('total_employees', 0)).border = header_border
        worksheet.cell(row=row_num, column=6, value=grand_total.get('total_absent', 0)).border = header_border
        worksheet.cell(row=row_num, column=7, value=grand_total.get('lwp', 0)).border = header_border
        worksheet.cell(row=row_num, column=8, value=grand_total.get('total_leave', 0)).border = header_border
        worksheet.cell(row=row_num, column=9, value=grand_total.get('total_late', 0)).border = header_border
        worksheet.cell(row=row_num, column=10, value=grand_total.get('travelling', 0)).border = header_border
        worksheet.cell(row=row_num, column=11, value=grand_total.get('total_present', 0)).border = header_border
        worksheet.cell(row=row_num, column=12, value=grand_total.get('new_joiners', 0)).border = header_border
        worksheet.cell(row=row_num, column=13, value=grand_total.get('resigned', 0)).border = header_border
        worksheet.cell(row=row_num, column=14, value='').border = header_border  # Empty for contact person
        worksheet.cell(row=row_num, column=15, value='').border = header_border  # Empty for comment
        # Save the workbook to a binary stream and encode it as base64
        output = BytesIO()
        workbook.save(output)
        output.seek(0)
        self.excel_file = base64.b64encode(output.read())
        self.file_name = 'Daily_Attendance_Recap.xls'

