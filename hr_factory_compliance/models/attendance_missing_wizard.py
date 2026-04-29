from odoo import models, fields
from datetime import datetime
import io
import base64
import xlsxwriter

from collections import defaultdict
from datetime import datetime, time
import xlsxwriter



class AttendanceMissingWizard(models.TransientModel):
    _name = 'attendance.missing.wizard'
    _description = 'Attendance In Out Missing Report Wizard'

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company
    )

    department_ids = fields.Many2many(
        'hr.department',
        string='Departments'
    )

    date_from = fields.Date(string='Date From', required=True)
    date_to = fields.Date(string='Date To', required=True)

    file_data = fields.Binary('File')
    file_name = fields.Char('File Name')

    def action_download_excel(self):
        import io
        import base64
        from collections import defaultdict
        from datetime import datetime, time
        import xlsxwriter

        # ---------------- Workbook Setup ----------------
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Attendance Missing')

        # ---------------- Styles ----------------
        title = workbook.add_format({
            'bold': True, 'font_size': 14, 'align': 'center',
            'bg_color': '#1F4E78', 'font_color': 'white'
        })
        subtitle = workbook.add_format({
            'bold': True, 'font_size': 11, 'align': 'center',
            'bg_color': '#D9D9D9'
        })
        header = workbook.add_format({
            'bold': True, 'border': 1, 'align': 'center',
            'bg_color': '#4F81BD', 'font_color': 'white'
        })
        cell = workbook.add_format({'border': 1})
        bold = workbook.add_format({'bold': True})
        section = workbook.add_format({'bold': True, 'font_size': 11, 'bg_color': '#FCD5B4'})
        date_format = workbook.add_format({'border': 1, 'num_format': 'yyyy-mm-dd'})

        row = 0
        sheet.merge_range(row, 0, row, 11, 'Attendance In / Out Time Missing Report', title)
        row += 1
        sheet.merge_range(
            row, 0, row, 11,
            f"Company: {self.company_id.name} | Period: {self.date_from} to {self.date_to}",
            subtitle
        )
        row += 2

        # ---------------- Employees ----------------
        emp_domain = [('company_id', '=', self.company_id.id)]
        if self.department_ids:
            emp_domain.append(('department_id', 'in', self.department_ids.ids))
        employees = self.env['hr.employee'].search(emp_domain, order='department_id, name')

        # ---------------- Attendance ----------------
        start_dt = datetime.combine(self.date_from, time.min)
        end_dt = datetime.combine(self.date_to, time.max)
        attendances = self.env['hr.attendance'].search([
            ('employee_id', 'in', employees.ids),
            ('check_in', '>=', start_dt),
            ('check_in', '<=', end_dt)
        ])

        # Map attendances by employee
        att_map = defaultdict(list)
        for att in attendances:
            att_map[att.employee_id.id].append(att)

        # ---------------- Group by Department ----------------
        dept_map = defaultdict(list)
        for emp in employees:
            dept_map[emp.department_id].append(emp)

        # ---------------- Headers ----------------
        headers = [
            'SL', 'Emp Code', 'Card/Fing ID', 'Name',
            'Designation', 'Join Date', 'Shift',
            'Time In', 'Time Out', 'Late (M)', 'Status', 'Remarks'
        ]

        sl = 1
        for dept, emp_list in dept_map.items():
            sheet.write(row, 0, f"Department: {dept.name}", section)
            row += 1

            # Write header
            for col, h in enumerate(headers):
                sheet.write(row, col, h, header)
            row += 1

            dept_total = 0

            for emp in emp_list:
                records = att_map.get(emp.id)
                status = ''
                time_in = ''
                time_out = ''
                remarks = ''

                if records:
                    att = records[0]
                    ci = att.check_in
                    co = att.check_out

                    if ci:
                        time_in = ci.strftime('%H:%M')

                    # Determine Missing Type
                    if not ci and not co:
                        status = 'Absent'
                        remarks = 'Attendance Missing'
                    elif ci and not co:
                        status = 'Absent'
                        remarks = 'Checkout Missing'
                    elif ci and co:
                        diff_seconds = (co - ci).total_seconds()
                        if diff_seconds <= 60:
                            status = 'Absent'
                            remarks = 'Checkout Too Short'
                            time_out = co.strftime('%H:%M')
                        else:
                            status = 'Present'
                            time_out = co.strftime('%H:%M')
                else:
                    status = 'Absent'
                    remarks = 'Attendance Missing'

                sheet.write_row(row, 0, [
                    sl,
                    emp.employee_id_serial or '',
                    emp.employee_id_serial or '',
                    emp.name or '',
                    emp.job_id.name or '',
                    emp.initial_employment_date.strftime('%d-%b-%Y') if emp.initial_employment_date else '',
                    emp.resource_calendar_id.name or '',
                    time_in,
                    time_out,
                    '',  # Late (M)
                    status,
                    remarks
                ], cell)

                row += 1
                sl += 1
                dept_total += 1

            sheet.write(row, 0, f"Total Employees: {dept_total}", bold)
            row += 2

        # ---------------- Column Widths ----------------
        sheet.set_column('A:A', 5)
        sheet.set_column('B:C', 15)
        sheet.set_column('D:D', 25)
        sheet.set_column('E:E', 20)
        sheet.set_column('F:F', 15)
        sheet.set_column('G:G', 12)
        sheet.set_column('H:I', 12)
        sheet.set_column('J:J', 10)
        sheet.set_column('K:K', 12)
        sheet.set_column('L:L', 25)

        # ---------------- Optional Enhancements ----------------
        if headers:
            sheet.autofilter(2, 0, row - 1, len(headers) - 1)
        sheet.freeze_panes(3, 0)

        # ---------------- Signature Section ----------------
        row += 2  # space after table
        sig_roles = ['Prepared By', 'Quality', 'Cutting', 'Finishing', 'Production', 'Checked By']
        col_positions = [0, 2, 4, 6, 8, 10]
        sig_format = workbook.add_format({'bold': True, 'bg_color': '#D9D9D9', 'align': 'center'})

        for col, role in zip(col_positions, sig_roles):
            sheet.write(row, col, role, sig_format)
        row += 3
        for col in col_positions:
            sheet.write(row, col, "____________________", cell)

        # ---------------- Save Workbook ----------------
        workbook.close()
        output.seek(0)
        self.file_data = base64.b64encode(output.read())
        self.file_name = 'Attendance_In_Out_Missing.xlsx'

        return {
            'type': 'ir.actions.act_url',
            'url': (
                f'web/content/?model=attendance.missing.wizard&id={self.id}'
                f'&field=file_data&filename={self.file_name}&download=true'
            ),
            'target': 'self',
        }

