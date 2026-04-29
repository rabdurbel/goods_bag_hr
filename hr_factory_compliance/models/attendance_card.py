from odoo import models, fields
from datetime import datetime, timedelta


class AttendanceCardWizard(models.TransientModel):
    _name = 'attendance.card.wizard'
    _description = 'Attendance Card Wizard'

    company_id = fields.Many2one(
        'res.company',
        required=True,
        default=lambda self: self.env.company
    )

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees',
        domain="[('company_id','=',company_id)]",
        required=True
    )

    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)

    # -------------------------------------------------
    # Report Action
    # -------------------------------------------------
    def action_print_pdf(self):
        return self.env.ref(
            'hr_factory_compliance.action_attendance_card_pdf'
        ).report_action(self)

    # -------------------------------------------------
    # Custom Shift (employee.work.shift)
    # -------------------------------------------------
    def _get_custom_shift(self, employee, work_date):
        assign = employee.employee_shift_ids.filtered(
            lambda s: s.date_from <= work_date <= s.date_to
        )
        if not assign:
            return '', '', ''

        shift = assign[0].shift_name
        if not shift:
            return '', '', ''

        def float_to_time(val):
            h = int(val)
            m = int((val % 1) * 60)
            return f"{h:02d}:{m:02d}"

        return (
            shift.name,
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
    # Special Weekend (employee.weekend.days)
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
    # MAIN METHOD
    # -------------------------------------------------
    def get_lines(self, employee):

        lines = []

        summary = {
            'present': 0,
            'absent': 0,
            'weekly': 0,               # Contract Weekend
            'special_weekend': 0,      # Special Weekend
            'leave': 0,
            'public_holiday': 0,
            'working_days': 0,
            'total_ot': 0.0,
            'total_late': 0.0,
            'total_early': 0.0,
        }

        date_from = fields.Date.from_string(self.date_from)
        date_to = fields.Date.from_string(self.date_to)

        all_dates = [
            date_from + timedelta(days=i)
            for i in range((date_to - date_from).days + 1)
        ]

        # ---------------- Attendance ----------------
        attendances = self.env['hr.attendance'].search([
            ('employee_id', '=', employee.id),
            ('check_in', '>=', self.date_from),
            ('check_in', '<=', self.date_to)
        ])

        attendance_map = {}
        for att in attendances:
            attendance_map.setdefault(att.check_in.date(), []).append(att)

        # ---------------- Leave ----------------
        leave_dates = set()
        leaves = self.env['hr.leave'].search([
            ('employee_id', '=', employee.id),
            ('state', '=', 'validate'),
            ('request_date_from', '<=', self.date_to),
            ('request_date_to', '>=', self.date_from)
        ])
        for lv in leaves:
            start = max(fields.Date.from_string(lv.request_date_from), date_from)
            end = min(fields.Date.from_string(lv.request_date_to), date_to)
            for i in range((end - start).days + 1):
                leave_dates.add(start + timedelta(days=i))

        # ---------------- Public Holiday ----------------
        holiday_dates = set()
        cal = employee.resource_calendar_id
        if cal:
            for gh in cal.global_leave_ids:
                start = max(fields.Date.from_string(gh.date_from), date_from)
                end = min(fields.Date.from_string(gh.date_to), date_to)
                for i in range((end - start).days + 1):
                    holiday_dates.add(start + timedelta(days=i))

        # ---------------- Loop Days ----------------
        for day in all_dates:
            time_in = time_out = ''
            late = early = ot = 0.0
            remarks = ''

            # Resolve Shift
            shift_name, s_from, s_to = self._get_custom_shift(employee, day)
            if not shift_name:
                shift_name, s_from, s_to = self._get_calendar_shift(employee, day)

            shift_time = f"{s_from}-{s_to}" if s_from and s_to else ''

            # ---------- Present ----------
            if day in attendance_map:
                att = attendance_map[day][0]
                ci = fields.Datetime.from_string(att.check_in)
                co = fields.Datetime.from_string(att.check_out) if att.check_out else None

                time_in = ci.strftime('%H:%M')
                time_out = co.strftime('%H:%M') if co else ''

                if s_from:
                    ss = datetime.combine(day, datetime.strptime(s_from, "%H:%M").time())
                    if ci > ss:
                        late = (ci - ss).seconds / 60

                if s_to and co:
                    se = datetime.combine(day, datetime.strptime(s_to, "%H:%M").time())
                    if co < se:
                        early = (se - co).seconds / 60
                    elif co > se:
                        ot = round((co - se).seconds / 3600, 2)

                status = 'P'
                summary['present'] += 1
                summary['working_days'] += 1
                summary['total_late'] += late
                summary['total_early'] += early
                summary['total_ot'] += ot

            # ---------- Leave ----------
            elif day in leave_dates:
                status = 'L'
                summary['leave'] += 1

            # ---------- Public Holiday ----------
            elif day in holiday_dates:
                status = 'PH'
                summary['public_holiday'] += 1

            # ---------- Special Weekend ----------
            elif self._is_special_weekend(employee, day):
                status = 'SW'
                summary['special_weekend'] += 1

            # ---------- Contract Weekend ----------
            elif self._is_contract_weekend(employee, day):
                status = 'W'
                summary['weekly'] += 1

            # ---------- Absent ----------
            else:
                status = 'A'
                summary['absent'] += 1
                summary['working_days'] += 1

            lines.append({
                'date': day.strftime('%d-%m-%Y'),
                'status': status,
                'shift': shift_name,
                'shift_time': shift_time,
                'time_in': time_in,
                'time_out': time_out,
                'late': round(late, 1),
                'early_out': round(early, 1),
                'ot': ot,
                'remarks': remarks,
            })

        summary['total_weekend'] = (
            summary['weekly'] + summary['special_weekend']
        )

        return {
            'lines': lines,
            'summary': summary
        }




# from odoo import models, fields
# from datetime import datetime, date, time, timedelta
#
# class AttendanceCardWizard(models.TransientModel):
#     _name = 'attendance.card.wizard'
#     _description = 'Attendance Card Wizard'
#
#     company_id = fields.Many2one(
#         'res.company',
#         required=True,
#         default=lambda self: self.env.company
#     )
#
#     employee_ids = fields.Many2many(
#         'hr.employee',
#         string='Employees',
#         domain="[('company_id','=',company_id)]",
#         required=True
#     )
#
#     date_from = fields.Date(required=True)
#     date_to = fields.Date(required=True)
#
#     # -------------------------
#     # Report Actions
#     # -------------------------
#     def action_print_pdf(self):
#         return self.env.ref(
#             'hr_factory_compliance.action_attendance_card_pdf'
#         ).report_action(self)
#
#     def action_print_xlsx(self):
#         return self.env.ref(
#             'hr_factory_compliance.action_attendance_card_xlsx'
#         ).report_action(self)
#
#     # -------------------------
#     # Shift Time from Calendar
#     # -------------------------
#     def _get_shift_time(self, employee, work_date):
#         calendar = employee.resource_calendar_id
#         if not calendar:
#             return ('', '', '')
#
#         weekday = str(work_date.weekday())
#         attendance = calendar.attendance_ids.filtered(
#             lambda a: a.dayofweek == weekday
#         )
#         if not attendance:
#             return ('', '', '')
#
#         att = attendance[0]
#
#         def f2t(val):
#             h = int(val)
#             m = int((val % 1) * 60)
#             return f"{h:02d}:{m:02d}"
#
#         start = f2t(att.hour_from)
#         end = f2t(att.hour_to)
#
#         return start, end, f"{start}-{end}"
#
#     # -------------------------
#     # Get Attendance Lines with Leave, Holiday, Weekend, Absent
#     # -------------------------
#     def get_lines(self, employee):
#         lines = []
#         date_from = fields.Date.from_string(self.date_from)
#         date_to = fields.Date.from_string(self.date_to)
#
#         total_days = (date_to - date_from).days + 1
#         all_dates = [date_from + timedelta(days=i) for i in range(total_days)]
#
#         # Fetch all attendance records in range
#         attendance_records = self.env['hr.attendance'].search([
#             ('employee_id', '=', employee.id),
#             ('check_in', '>=', self.date_from),
#             ('check_out', '<=', self.date_to)
#         ])
#         attendance_dict = {fields.Date.to_string(a.check_in.date()): a for a in attendance_records}
#
#         # Fetch leave records
#         leave_records = self.env['hr.leave'].search([
#             ('employee_id', '=', employee.id),
#             ('state', '=', 'validate'),
#             '|', ('request_date_from', '<=', self.date_to),
#                  ('request_date_to', '>=', self.date_from)
#         ])
#
#         leave_dates = set()
#         for leave in leave_records:
#             leave_start = max(fields.Date.from_string(leave.request_date_from), date_from)
#             leave_end = min(fields.Date.from_string(leave.request_date_to), date_to)
#             num_days = (leave_end - leave_start).days + 1
#             leave_dates.update([leave_start + timedelta(days=i) for i in range(num_days)])
#
#         # Fetch holidays (from hr.leave with leave type that is considered holiday)
#         holiday_records = self.env['resource.calendar.leaves'].search([
#             ('calendar_id', '=', employee.resource_calendar_id.id)
#         ])
#
#         holiday_dates = set()
#         for holiday in employee.resource_calendar_id.global_leave_ids:
#             # Limit holiday range to the report range
#             start_date = max(fields.Date.from_string(holiday.date_from), date_from)
#             end_date = min(fields.Date.from_string(holiday.date_to), date_to)
#             for i in range((end_date - start_date).days + 1):
#                 holiday_dates.add(start_date + timedelta(days=i))
#
#         # Iterate over all dates
#         for current_date in all_dates:
#             date_str = fields.Date.to_string(current_date)
#             att = attendance_dict.get(date_str)
#
#             shift_start, shift_end, shift_time = self._get_shift_time(employee, current_date)
#
#             # Initialize default values
#             time_in = ''
#             time_out = ''
#             late = 0.0
#             early_out = 0.0
#             ot = 0.0
#
#             # Determine status
#             if att:
#                 # Attendance present
#                 check_in = fields.Datetime.from_string(att.check_in)
#                 check_out = fields.Datetime.from_string(att.check_out) if att.check_out else None
#                 time_in = check_in.strftime('%H:%M')
#                 time_out = check_out.strftime('%H:%M') if check_out else ''
#
#                 fmt = "%H:%M"
#                 # Late
#                 if shift_start and check_in:
#                     shift_start_dt = datetime.combine(current_date, datetime.strptime(shift_start, fmt).time())
#                     if check_in > shift_start_dt:
#                         late = round((check_in - shift_start_dt).seconds / 60, 1)
#                 # Early Out and OT
#                 if shift_end and check_out:
#                     shift_end_dt = datetime.combine(current_date, datetime.strptime(shift_end, fmt).time())
#                     if check_out < shift_end_dt:
#                         early_out = round((shift_end_dt - check_out).seconds / 60, 1)
#                     elif check_out > shift_end_dt:
#                         total_minutes = (check_out - shift_end_dt).seconds / 60
#                         full_hours, rem_minutes = divmod(total_minutes, 60)
#                         ot_hours = full_hours
#                         if rem_minutes > 25 and rem_minutes < 55:
#                             ot_hours += 0.5
#                         elif rem_minutes >= 55:
#                             ot_hours += 1
#                         ot = ot_hours
#
#                 status = 'P'
#
#             elif current_date in leave_dates:
#                 status = 'L'  # Leave
#             elif current_date in holiday_dates:
#                 status = 'H'  # Holiday
#             elif current_date.weekday() in [5,6]:  # Weekend
#                 status = 'W'
#             else:
#                 status = 'A'  # Absent
#
#             lines.append({
#                 'date': current_date,
#                 'status': status,
#                 'shift': employee.resource_calendar_id.name or '',
#                 'shift_time': shift_time,
#                 'time_in': time_in,
#                 'time_out': time_out,
#                 'late': late,
#                 'early_out': early_out,
#                 'ot': ot,
#                 'remarks': ''
#             })

        return lines
