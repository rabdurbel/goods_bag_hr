from odoo import models, fields
import io
import base64
import xlsxwriter
from datetime import timedelta, datetime

from odoo import models, fields
import io
import base64
import xlsxwriter
from datetime import timedelta, datetime


class ContinuousAbsentWizard(models.TransientModel):
    _name = 'continuous.absent.wizard'
    _description = 'Continuous Absent Excel Report'

    company_id = fields.Many2one(
        'res.company',
        default=lambda self: self.env.company,
        required=True
    )
    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)

    # -------------------------------------------------
    # Special Weekend (Employee Specific)
    # -------------------------------------------------
    def _is_special_weekend(self, employee, work_date):
        if not employee.employee_weekend_eligible:
            return False

        weekday_field = [
            'monday', 'tuesday', 'wednesday',
            'thursday', 'friday', 'saturday', 'sunday'
        ][work_date.weekday()]

        recs = employee.employee_weekend_ids.filtered(
            lambda w:
                w.date_from <= work_date <= w.date_to
                and getattr(w, weekday_field)
        )
        return bool(recs)

    # -------------------------------------------------
    # Contract Weekend (hr.contract)
    # -------------------------------------------------
    def _is_contract_weekend(self, employee, work_date):
        contract = employee.contract_id
        if not contract:
            return False

        weekday_field = [
            'monday', 'tuesday', 'wednesday',
            'thursday', 'friday', 'saturday', 'sunday'
        ][work_date.weekday()]

        return bool(getattr(contract, weekday_field, False))

    # -------------------------------------------------
    # Excel Download Action
    # -------------------------------------------------
    def action_download_excel(self):
        employees = self.env['hr.employee'].search([
            ('company_id', '=', self.company_id.id),
            ('active', '=', True),
        ])

        attendance_obj = self.env['hr.attendance']
        leave_obj = self.env['hr.leave']

        report_lines = []
        total_absent_days = 0
        total_absent_employee = 0

        for emp in employees:
            absent_days = 0
            current_date = self.date_from

            while current_date <= self.date_to:
                date_start = datetime.combine(
                    current_date, datetime.min.time()
                )
                date_end = datetime.combine(
                    current_date, datetime.max.time()
                )

                # 1️⃣ Contract Weekend
                if self._is_contract_weekend(emp, current_date):
                    current_date += timedelta(days=1)
                    continue

                # 2️⃣ Special Weekend
                if self._is_special_weekend(emp, current_date):
                    current_date += timedelta(days=1)
                    continue

                # 3️⃣ Approved Leave
                leave = leave_obj.search([
                    ('employee_id', '=', emp.id),
                    ('state', '=', 'validate'),
                    ('date_from', '<=', date_end),
                    ('date_to', '>=', date_start),
                ], limit=1)

                if leave:
                    current_date += timedelta(days=1)
                    continue

                # 4️⃣ Attendance
                attendance = attendance_obj.search([
                    ('employee_id', '=', emp.id),
                    ('check_in', '>=', date_start),
                    ('check_in', '<=', date_end),
                ], limit=1)

                if not attendance:
                    absent_days += 1

                current_date += timedelta(days=1)

            if absent_days > 0:
                total_absent_employee += 1
                total_absent_days += absent_days

                report_lines.append({
                    'emp': emp,
                    'absent_days': absent_days,
                })

        # =================================================
        # EXCEL GENERATION WITH COLORS
        # =================================================
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Absent Report')

        # ---------------- Formats ----------------
        title_fmt = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'font_size': 14,
            'bg_color': '#4F81BD',
            'font_color': 'white'
        })

        sub_title_fmt = workbook.add_format({
            'align': 'center',
            'valign': 'vcenter',
            'font_size': 11,
            'bg_color': '#D9E1F2'
        })

        header_fmt = workbook.add_format({
            'bold': True,
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#BDD7EE'
        })

        cell_fmt = workbook.add_format({'border': 1})
        date_fmt = workbook.add_format({
            'border': 1,
            'num_format': 'dd-mmm-yyyy'
        })

        alt_row_fmt = workbook.add_format({'bg_color': '#F2F2F2', 'border': 1})

        # ---------------- Company Info ----------------
        sheet.merge_range('A1:H1', self.company_id.name or '', title_fmt)

        company_address = ', '.join(filter(None, [
            self.company_id.street,
            self.company_id.street2,
            self.company_id.city,
            self.company_id.state_id.name if self.company_id.state_id else None,
            self.company_id.country_id.name if self.company_id.country_id else None,
        ]))
        sheet.merge_range('A2:H2', company_address, sub_title_fmt)

        # ---------------- Report Title ----------------
        sheet.merge_range('A4:H4', 'Continuous Absent Report', title_fmt)
        sheet.merge_range('A5:H5', f'Date Range: {self.date_from} to {self.date_to}', sub_title_fmt)

        # ---------------- Summary ----------------
        sheet.write('A7', 'Total Absent Employee', header_fmt)
        sheet.write('B7', total_absent_employee, cell_fmt)
        sheet.write('D7', 'Total Absent Days', header_fmt)
        sheet.write('E7', total_absent_days, cell_fmt)

        # ---------------- Table Header ----------------
        row = 9
        headers = [
            'SL No',
            'ID No',
            'Employee Name',
            'Designation',
            'DOJ',
            'Absent Days',
            'Line',
            'Account Number'
        ]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_fmt)

        # ---------------- Table Data ----------------
        row += 1
        sl = 1
        for line in report_lines:
            emp = line['emp']
            row_fmt = cell_fmt if row % 2 == 0 else alt_row_fmt  # Alternating row color

            sheet.write(row, 0, sl, row_fmt)
            sheet.write(row, 1, emp.employee_id_serial or '', row_fmt)
            sheet.write(row, 2, emp.name or '', row_fmt)
            sheet.write(row, 3, emp.job_title or '', row_fmt)

            if emp.initial_employment_date:
                sheet.write_datetime(
                    row,
                    4,
                    datetime.combine(emp.initial_employment_date, datetime.min.time()),
                    date_fmt
                )
            else:
                sheet.write(row, 4, '', row_fmt)

            sheet.write(row, 5, line['absent_days'], row_fmt)
            sheet.write(row, 6, emp.line_id.name if emp.line_id else '', row_fmt)
            sheet.write(row, 7, emp.p_bank_account_no or '', row_fmt)

            row += 1
            sl += 1

        # ---------------- Adjust Column Widths ----------------
        sheet.set_column('A:A', 8)
        sheet.set_column('B:B', 15)
        sheet.set_column('C:C', 25)
        sheet.set_column('D:D', 20)
        sheet.set_column('E:E', 15)
        sheet.set_column('F:F', 12)
        sheet.set_column('G:G', 15)
        sheet.set_column('H:H', 20)

        workbook.close()
        output.seek(0)

        attachment = self.env['ir.attachment'].create({
            'name': 'Continuous_absent_report.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
        })

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }
