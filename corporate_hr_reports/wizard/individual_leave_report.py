from odoo import fields, models, api
import json
import io
import xlsxwriter
from datetime import datetime, timedelta
import base64
from odoo.exceptions import UserError

class IndividualLeaveReports(models.TransientModel):
    _name = "individual.leave.report.wizard"
    _description = "Individual Leave Reports Wizard"

    employee_id = fields.Many2one('hr.employee', string="Employee", required=True)
    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)

    @api.onchange('year')
    def _onchange_year(self):
        if self.year:
            self.date_from = f"{self.year}-01-01"
            self.date_to = f"{self.year}-12-31"

    def get_month_and_year(self, date_obj):
        # Extract the month name and year from the date object
        new_date_obj = date_obj + timedelta(days=6)
        month_name = new_date_obj.strftime("%B")  # Full month name
        year = new_date_obj.strftime("%Y")
        return month_name, year

    # @api.onchange('employee_id')
    def individual_leave_report_generate(self):
        self.ensure_one()
        if not self.employee_id:
            return
        # Calculate leave allocations and usages
        leave_lines = []
        joining_date = self.employee_id.initial_employment_date
        date_to = self.date_to
        # Days employed calculation up to date_to
        days_employed = (date_to - joining_date).days if joining_date else 0
        # Effective date range considering joining date
        effective_start = self.date_from

        # Fetch leaves within selected date range
        sick_leaves = self._get_leaves('Sick Leave', effective_start)
        casual_leaves = self._get_leaves('Casual Leave', effective_start)
        lieu_leaves = self._get_leaves('Lieu Leave', effective_start)
        earned_leaves = self._get_leaves('Earn Leave', effective_start)

        # Calculate allocated amounts
        # Sick Leave
        if days_employed < 180:
            allocated_sick = (days_employed // 30) * 9
        else:
            allocated_sick = 126  # Annual allocation
        sick_balance = allocated_sick - sum(sick_leaves.mapped('number_of_hours_display'))

        leave_lines.append({
            'leave_name': 'Sick Leave',
            'allocated_amount': allocated_sick,
            'entertained': sum(sick_leaves.mapped('number_of_hours_display')),
            'balance': max(0, sick_balance)
        })

        # Casual Leave
        allocated_casual = 90 if days_employed >= 180 else 0
        leave_lines.append({
            'leave_name': 'Casual Leave',
            'allocated_amount': allocated_casual,
            'entertained': sum(casual_leaves.mapped('number_of_hours_display')),
            'balance': max(0, allocated_casual - sum(casual_leaves.mapped('number_of_hours_display')))
        })

        # Lieu Leave
        lieu_attendances = self.env['hr.attendance'].search_count([
            ('employee_id', '=', self.employee_id.id),
            ('check_in', '>=', effective_start),
            ('check_out', '<=', self.date_to),
            ('emp_status', 'in', ['lieu', 'lieu_applied'])
        ])
        allocated_lieu = lieu_attendances * 9
        leave_lines.append({
            'leave_name': 'Lieu Leave',
            'allocated_amount': allocated_lieu,
            'entertained': sum(lieu_leaves.mapped('number_of_hours_display')),
            'balance': allocated_lieu - sum(lieu_leaves.mapped('number_of_hours_display'))
        })

        # Earned Leave
        attendances = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee_id.id),
            ('check_in', '>=', effective_start),
            ('check_in', '<=', self.date_to)
        ])
        allocated_earned = (len(attendances) // 18) * 9
        leave_lines.append({
            'leave_name': 'Earned Leave',
            'allocated_amount': allocated_earned,
            'entertained': sum(earned_leaves.mapped('number_of_hours_display')),
            'balance': allocated_earned - sum(earned_leaves.mapped('number_of_hours_display'))
        })
        return leave_lines

    def _get_leaves(self, leave_type, effective_start):
        return self.env['hr.leave'].search([
            ('employee_id', '=', self.employee_id.id),
            ('state', '=', 'validate'),
            ('date_from', '>=', effective_start),
            ('date_to', '<=', self.date_to),
            ('holiday_status_id.name', '=', leave_type)
        ])

    def action_generate_excel_report(self):
        leave_data = self.individual_leave_report_generate()

        if not leave_data:
            raise UserError("No leave data available to generate the report.")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output)
        sheet = workbook.add_worksheet('Leave Report')

        # Formatting
        bold_format = workbook.add_format({'bold': True, 'font_size': 12})
        header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'align': 'center'})
        sheet.set_column('A:D', 20)  # Adjust column width

        # Employee Information
        employee = self.employee_id.name or "N/A"
        department = self.employee_id.department_id.name or "N/A"
        company = self.employee_id.company_id.name or "N/A"

        sheet.write('A1', "Employee Name:", bold_format)
        sheet.write('B1', employee)
        sheet.write('A2', "Department:", bold_format)
        sheet.write('B2', department)
        sheet.write('A3', "Company:", bold_format)
        sheet.write('B3', company)

        # Leave Details Header
        headers = ['Leave Type', 'Allocated Amount', 'Entertained', 'Balance']
        for col, header in enumerate(headers):
            sheet.write(5, col, header, header_format)

        # Write Leave Data
        row = 6
        for leave in leave_data:
            sheet.write(row, 0, leave['leave_name'])
            sheet.write(row, 1, leave['allocated_amount'])
            sheet.write(row, 2, leave['entertained'])
            sheet.write(row, 3, leave['balance'])
            row += 1

        workbook.close()
        report_data = output.getvalue()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'employee_leave_report.xlsx'

        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'individual.leave.report.wizard',
            'target': 'new',
            'res_id': self.id
        }