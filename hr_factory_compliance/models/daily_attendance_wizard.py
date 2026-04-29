# -*- coding: utf-8 -*-
import io
import base64
import xlsxwriter
from datetime import datetime, timedelta

from odoo import models, fields, api


class DailyAttendanceWizard(models.TransientModel):
    _name = 'daily.attendance.wizard'
    _description = 'Daily Attendance Excel Report'

    company_id = fields.Many2one(
        'res.company',
        default=lambda self: self.env.company,
        required=True
    )

    date = fields.Date(
        string='Attendance Date',
        default=fields.Date.context_today,
        required=True
    )

    # -------------------------------------------------
    # Custom Shift (employee.work.shift)
    # -------------------------------------------------
    def _get_custom_shift(self, employee, work_date):
        # শুধুমাত্র valid date_from & date_to filter করব
        assign = employee.employee_shift_ids.filtered(
            lambda s: s.date_from and s.date_to and s.date_from <= work_date <= s.date_to
        )
        if not assign:
            return '', '', ''

        shift = assign[0]
        if not shift.shift_name:
            return '', '', ''

        def float_to_time(val):
            h = int(val)
            m = int((val % 1) * 60)
            return f"{h:02d}:{m:02d}"

        return (
            shift.shift_name.name,
            float_to_time(shift.shift_start_time),
            float_to_time(shift.shift_end_time)
        )

    # -------------------------------------------------
    # Calendar Shift (fallback)
    # -------------------------------------------------
    def _get_calendar_shift(self, employee, work_date):
        cal = employee.resource_calendar_id
        if not cal:
            return '', '', ''

        weekday = str(work_date.weekday())
        attendance = cal.attendance_ids.filtered(
            lambda a: a.dayofweek == weekday
        )
        if not attendance:
            return '', '', ''

        att = attendance[0]

        def float_to_time(val):
            h = int(val)
            m = int((val % 1) * 60)
            return f"{h:02d}:{m:02d}"

        return (
            cal.name,
            float_to_time(att.hour_from),
            float_to_time(att.hour_to)
        )

    # -------------------------------------------------
    # Special Weekend
    # -------------------------------------------------
    def _is_special_weekend(self, employee, work_date):
        if not employee.employee_weekend_eligible:
            return False

        weekday_field = [
            'monday', 'tuesday', 'wednesday',
            'thursday', 'friday', 'saturday', 'sunday'
        ][work_date.weekday()]

        recs = employee.employee_weekend_ids.filtered(
            lambda w: w.date_from <= work_date <= w.date_to and getattr(w, weekday_field)
        )
        return bool(recs)

    # -------------------------------------------------
    # Contract Weekend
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
    # DOWNLOAD EXCEL
    # -------------------------------------------------
    def action_download_excel(self):
        work_date = fields.Date.from_string(self.date)

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        ws = workbook.add_worksheet('Daily Attendance')

        # ---------------- Formats ----------------
        title = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center'})
        header = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        txt = workbook.add_format({'border': 1})
        center = workbook.add_format({'border': 1, 'align': 'center'})
        summary_green = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#C6EFCE'})
        summary_red = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#FFC7CE'})
        summary_blue = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#BDD7EE'})

        # ---------------- Company Info ----------------
        ws.merge_range('A1:O1', self.company_id.name, title)
        ws.merge_range('A2:O2', f'DAILY ATTENDANCE SHEET - {work_date.strftime("%d-%b-%Y")}', title)

        # ---------------- Header ----------------
        headers = [
            'SL', 'Emp ID', 'Employee Name', 'Designation', 'Department',
            'Join Date', 'Shift', 'Shift Time',
            'In Time', 'Out Time',
            'Late (Min)', 'Early (Min)', 'OT (Hour)',
            'Status', 'Remarks'
        ]

        row = 4
        for col, h in enumerate(headers):
            ws.write(row, col, h, header)
        row += 1
        sl = 1

        # ---------------- Summary ----------------
        summary = {'present': 0, 'absent': 0, 'leave': 0, 'holiday': 0, 'late': 0, 'ot': 0.0}

        employees = self.env['hr.employee'].search([('company_id', '=', self.company_id.id), ('active', '=', True)])

        # Attendance map
        attendances = self.env['hr.attendance'].search([
            ('employee_id', 'in', employees.ids),
            ('check_in', '>=', datetime.combine(work_date, datetime.min.time())),
            ('check_in', '<=', datetime.combine(work_date, datetime.max.time())),
        ])
        attendance_map = {att.employee_id.id: att for att in attendances}

        # Leave map
        leaves = self.env['hr.leave'].search([
            ('employee_id', 'in', employees.ids),
            ('state', '=', 'validate'),
            ('request_date_from', '<=', self.date),
            ('request_date_to', '>=', self.date),
        ])
        leave_emp_ids = leaves.mapped('employee_id').ids

        # Holidays
        holidays = set()
        for emp in employees:
            cal = emp.resource_calendar_id
            if cal:
                for gh in cal.global_leave_ids:
                    if gh.date_from.date() <= work_date <= gh.date_to.date():
                        holidays.add(emp.id)

        # ---------------- Employee Loop ----------------
        for emp in employees:
            time_in = time_out = ''
            late = early = ot = 0.0

            shift, s_from, s_to = self._get_custom_shift(emp, work_date)
            if not shift:
                shift, s_from, s_to = self._get_calendar_shift(emp, work_date)
            shift_time = f"{s_from}-{s_to}" if s_from and s_to else ''

            att = attendance_map.get(emp.id)
            if att:
                if att.check_in:
                    ci = fields.Datetime.from_string(att.check_in)
                    time_in = ci.strftime('%H:%M')
                if att.check_out:
                    co = fields.Datetime.from_string(att.check_out)
                    time_out = co.strftime('%H:%M')

                # Late calculation
                if s_from and att.check_in:
                    ss = datetime.combine(work_date, datetime.strptime(s_from, '%H:%M').time())
                    ci = fields.Datetime.from_string(att.check_in)
                    if ci > ss:
                        late = (ci - ss).seconds / 60

                # Early & OT
                if s_to and att.check_out:
                    se = datetime.combine(work_date, datetime.strptime(s_to, '%H:%M').time())
                    co = fields.Datetime.from_string(att.check_out)
                    if co < se:
                        early = (se - co).seconds / 60
                    elif co > se:
                        ot = round((co - se).seconds / 3600, 2)

                status = 'P'
                summary['present'] += 1
                if late:
                    summary['late'] += 1
                summary['ot'] += ot

            elif emp.id in leave_emp_ids:
                status = 'L'
                summary['leave'] += 1
            elif emp.id in holidays:
                status = 'H'
                summary['holiday'] += 1
            elif self._is_special_weekend(emp, work_date) or self._is_contract_weekend(emp, work_date):
                status = 'W'
            else:
                status = 'A'
                summary['absent'] += 1

            ws.write_row(row, 0, [
                sl,
                emp.employee_id_serial or '',
                emp.name or '',
                emp.job_id.name if emp.job_id else '',
                emp.department_id.name if emp.department_id else '',
                emp.initial_employment_date.strftime('%d-%b-%Y') if emp.initial_employment_date else '',
                shift,
                shift_time,
                time_in,
                time_out,
                round(late, 1),
                round(early, 1),
                round(ot, 2),
                status,
                ''
            ], txt)

            row += 1
            sl += 1

        # ---------------- Summary Box ----------------
        row += 2
        ws.write(row, 0, 'Present', summary_green)
        ws.write(row, 1, summary['present'], summary_green)
        ws.write(row, 3, 'Late', summary_blue)
        ws.write(row, 4, summary['late'], summary_blue)

        row += 1
        ws.write(row, 0, 'Absent', summary_red)
        ws.write(row, 1, summary['absent'], summary_red)
        ws.write(row, 3, 'Leave', summary_blue)
        ws.write(row, 4, summary['leave'], summary_blue)

        row += 1
        ws.write(row, 0, 'Over Time', summary_green)
        ws.write(row, 1, round(summary['ot'], 2), summary_green)
        ws.write(row, 3, 'Holiday', summary_blue)
        ws.write(row, 4, summary['holiday'], summary_blue)

        # ---------------- Column Width ----------------
        # Format: ws.set_column(first_col, last_col, width)
        ws.set_column('A:A', 5)  # SL
        ws.set_column('B:B', 15)  # Emp ID
        ws.set_column('C:C', 25)  # Employee Name
        ws.set_column('D:D', 20)  # Designation
        ws.set_column('E:E', 20)  # Department
        ws.set_column('F:F', 15)  # Join Date
        ws.set_column('G:G', 15)  # Shift
        ws.set_column('H:H', 20)  # Shift Time
        ws.set_column('I:J', 15)  # In Time, Out Time
        ws.set_column('K:M', 12)  # Late, Early, OT
        ws.set_column('N:N', 10)  # Status
        ws.set_column('O:O', 25)  # Remarks

        # ---------------- Finish ----------------
        workbook.close()
        output.seek(0)

        # 2. Save as ir.attachment
        attachment = self.env['ir.attachment'].create({
            'name': f'Daily_Attendance_{work_date.strftime("%d-%b-%Y")}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        # 3. Return URL for download
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }
