from odoo import fields, models, api
from datetime import datetime, timedelta

from odoo.exceptions import ValidationError


class OTGenerateWizard(models.TransientModel):
    _name = 'ot.generate.from.attendance'
    _description = "OT data generate from attendance model"

    company_id = fields.Many2one('res.company', string="Company", required=True)
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)

    ## new code for bel friday Ot counting
    #
    # def generate_ot_data_from_attendance(self):
    #     active_employees = self.env['hr.employee'].search([
    #         ('company_id', '=', self.company_id.id),
    #         ('contract_ids.state', '=', 'open'),
    #         ('ot_eligible', '=', True)
    #     ])
    #
    #     # Get all custom work days for the company in the date range
    #     custom_work_days = self.env['custom.day.status'].search([
    #         ('company', '=', self.company_id.id),
    #         ('date_from', '<=', self.date_to),
    #         ('date_to', '>=', self.date_from),
    #         ('day_status', '=', 'work_day')
    #     ])
    #
    #     # Create a dictionary for custom work dates with their ot_applied status
    #     custom_work_dates_with_ot = {}
    #     for custom_day in custom_work_days:
    #         # Create a range of dates for each custom day status record
    #         start = max(custom_day.date_from, self.date_from)
    #         end = min(custom_day.date_to, self.date_to)
    #         current = start
    #         while current <= end:
    #             custom_work_dates_with_ot[current] = custom_day.ot_applied
    #             current += timedelta(days=1)
    #
    #     # Fetch attendance records with OT hours
    #     attendance_records = self.env['hr.attendance'].search([
    #         ('employee_id', 'in', active_employees.ids),
    #         ('check_in', '>=', self.date_from),
    #         ('check_out', '<=', self.date_to),
    #         ('ot_hour', '>', 0)
    #     ])
    #
    #     if attendance_records:
    #         # Aggregate OT hours by employee (store as minutes for precise calculation)
    #         ot_data_minutes = {}
    #
    #         # Target date for special handling
    #         target_date = datetime.strptime('2026-03-13', '%Y-%m-%d').date()
    #
    #         for attendance in attendance_records:
    #             employee_id = attendance.employee_id.id
    #             attendance_date = attendance.check_in.date()
    #
    #             # Convert to minutes for precise calculation
    #             # ot_hour is in decimal hours (e.g., 4.5 = 4 hours 30 minutes)
    #             ot_minutes = int(attendance.ot_hour * 60)
    #
    #             # worked_hours is in decimal hours (e.g., 7.16 = 7 hours 9.6 minutes ≈ 7 hours 10 minutes)
    #             # But if it's stored as hours.minutes format, we need to handle differently
    #             worked_minutes = int(attendance.worked_hours * 60)
    #
    #             # Start with OT minutes
    #             minutes_to_add = ot_minutes
    #
    #             # Special handling for 2026-03-13: exclude OT, only add worked_hours
    #             if attendance_date == target_date:
    #                 # Only add worked_hours, exclude OT hours
    #                 minutes_to_add = worked_minutes
    #                 print(f"Special date {target_date}: Employee {attendance.employee_id.name} - "
    #                       f"Worked: {worked_minutes // 60}h {worked_minutes % 60}m, "
    #                       f"OT excluded: {ot_minutes // 60}h {ot_minutes % 60}m")
    #
    #             print(f"Date: {attendance_date}, Employee: {attendance.employee_id.name}, "
    #                   f"OT: {ot_minutes // 60}h {ot_minutes % 60}m, "
    #                   f"Worked: {worked_minutes // 60}h {worked_minutes % 60}m, "
    #                   f"Adding: {minutes_to_add // 60}h {minutes_to_add % 60}m")
    #
    #             # Check if this date is a custom work day
    #             if attendance_date in custom_work_dates_with_ot:
    #                 # If ot_applied is True, add minutes; if False, skip
    #                 if custom_work_dates_with_ot[attendance_date]:
    #                     if employee_id not in ot_data_minutes:
    #                         ot_data_minutes[employee_id] = 0
    #                     ot_data_minutes[employee_id] += minutes_to_add
    #                 # If ot_applied is False, skip this attendance
    #                 continue
    #             else:
    #                 # Not a custom work day, add minutes as normal
    #                 if employee_id not in ot_data_minutes:
    #                     ot_data_minutes[employee_id] = 0
    #                 ot_data_minutes[employee_id] += minutes_to_add
    #
    #         # Convert minutes back to decimal hours for storage
    #         ot_data = {}
    #         for employee_id, total_minutes in ot_data_minutes.items():
    #             # Convert minutes to decimal hours (e.g., 270 minutes = 4.5 hours)
    #             total_hours = total_minutes / 60.0
    #             ot_data[employee_id] = total_hours
    #
    #             # Print summary for each employee
    #             employee = self.env['hr.employee'].browse(employee_id)
    #             print(f"Employee: {employee.name} - Total: {total_minutes // 60}h {total_minutes % 60}m "
    #                   f"({total_hours:.2f} hours)")
    #
    #         # Create or update a record in employee.ot for each employee
    #         for employee_id, total_ot_hour in ot_data.items():
    #             existing_ot_record = self.env['employee.ot'].search([
    #                 ('employee', '=', employee_id),
    #                 ('ot_date', '=', self.date_from),
    #                 ('ot_date_to', '=', self.date_to),
    #             ], limit=1)
    #
    #             # Get employee name for the message
    #             employee = self.env['hr.employee'].browse(employee_id)
    #             remark_text = 'Generated from Attendance (Based on Custom Day OT Applied Setting)'
    #
    #             # Add special remark for employees with 2026-03-13 attendance
    #             has_target_date = any(
    #                 attendance.employee_id.id == employee_id and
    #                 attendance.check_in.date() == target_date
    #                 for attendance in attendance_records
    #             )
    #
    #             if has_target_date:
    #                 remark_text += ' - For 2026-03-13: Only worked_hours added (OT excluded)'
    #
    #             if existing_ot_record:
    #                 # Update the existing record
    #                 existing_ot_record.write({
    #                     'ot_hour': total_ot_hour,
    #                     'remarks': f'Updated from Attendance: {remark_text}',
    #                 })
    #             else:
    #                 # Create a new record
    #                 self.env['employee.ot'].create({
    #                     'employee_id': employee_id,
    #                     'employee': employee_id,
    #                     'ot_date': '2026-03-11',
    #                     'ot_date_to': '2026-03-31',
    #                     'ot_hour': total_ot_hour,
    #                     'remarks': remark_text,
    #                 })
    #
    #         # Show success notification with details
    #         custom_days_count = len(custom_work_dates_with_ot)
    #         employees_with_target_date = len([
    #             emp_id for emp_id in ot_data.keys()
    #             if any(
    #                 attendance.employee_id.id == emp_id and
    #                 attendance.check_in.date() == target_date
    #                 for attendance in attendance_records
    #             )
    #         ])
    #
    #         # Calculate total hours in minutes for display
    #         total_minutes_all = sum(ot_data_minutes.values())
    #
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'Success',
    #                 'message': f'OT records generated successfully!\n',
    #                 'type': 'success',
    #                 'sticky': False,
    #             },
    #         }
    #     else:
    #         # Show warning if no records found
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'No Records Found',
    #                 'message': 'No attendance records found with OT hours in the specified date range.',
    #                 'type': 'warning',
    #                 'sticky': False,
    #             },
    #         }


## previos ot applied_counting

    # def generate_ot_data_from_attendance(self):
    #     active_employees = self.env['hr.employee'].search([
    #         ('company_id', '=', self.company_id.id),
    #         ('contract_ids.state', '=', 'open'),
    #         ('ot_eligible', '=', True)
    #     ])
    #
    #     # Get all custom work days for the company in the date range
    #     custom_work_days = self.env['custom.day.status'].search([
    #         ('company', '=', self.company_id.id),
    #         ('date_from', '<=', self.date_to),
    #         ('date_to', '>=', self.date_from),
    #         ('day_status', '=', 'work_day')
    #     ])
    #
    #     # Create a dictionary for custom work dates with their ot_applied status
    #     custom_work_dates_with_ot = {}
    #     for custom_day in custom_work_days:
    #         # Create a range of dates for each custom day status record
    #         start = max(custom_day.date_from, self.date_from)
    #         end = min(custom_day.date_to, self.date_to)
    #         current = start
    #         while current <= end:
    #             custom_work_dates_with_ot[current] = custom_day.ot_applied
    #             current += timedelta(days=1)
    #
    #     # Fetch attendance records with OT hours
    #     attendance_records = self.env['hr.attendance'].search([
    #         ('employee_id', 'in', active_employees.ids),
    #         ('check_in', '>=', self.date_from),
    #         ('check_out', '<=', self.date_to),
    #         ('ot_hour', '>', 0)
    #     ])
    #
    #     if attendance_records:
    #         # Aggregate OT hours by employee
    #         ot_data = {}
    #         for attendance in attendance_records:
    #             employee_id = attendance.employee_id.id
    #             attendance_date = attendance.check_in.date()
    #
    #             # Check if this date is a custom work day
    #             if attendance_date in custom_work_dates_with_ot:
    #                 # If ot_applied is True, add OT; if False, skip (OT = 0)
    #                 if custom_work_dates_with_ot[attendance_date]:
    #                     # OT applied is True, so add OT
    #                     if employee_id not in ot_data:
    #                         ot_data[employee_id] = 0
    #                     ot_data[employee_id] += attendance.ot_hour
    #                 # If ot_applied is False, skip this attendance (OT = 0)
    #                 continue
    #             else:
    #                 # Not a custom work day, add OT as normal
    #                 if employee_id not in ot_data:
    #                     ot_data[employee_id] = 0
    #                 ot_data[employee_id] += attendance.ot_hour
    #
    #         # Create or update a record in employee.ot for each employee
    #         for employee_id, total_ot_hour in ot_data.items():
    #             existing_ot_record = self.env['employee.ot'].search([
    #                 ('employee', '=', employee_id),
    #                 ('ot_date', '=', self.date_from),
    #                 ('ot_date_to', '=', self.date_to),
    #             ], limit=1)
    #
    #             if existing_ot_record:
    #                 # Update the existing record
    #                 existing_ot_record.write({
    #                     'ot_hour': total_ot_hour,
    #                     'remarks': 'Updated from Attendance (Based on Custom Day OT Applied Setting)',
    #                 })
    #             else:
    #                 # Create a new record
    #                 self.env['employee.ot'].create({
    #                     'employee_id': employee_id,
    #                     'employee': employee_id,
    #                     'ot_date': '2026-03-11',
    #                     'ot_date_to': '2026-03-31',
    #                     'ot_hour': total_ot_hour,
    #                     'remarks': 'Generated from Attendance (Based on Custom Day OT Applied Setting)',
    #                 })
    #
    #         # Show success notification with count
    #         custom_days_count = len(custom_work_dates_with_ot)
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'Success',
    #                 'message': f'OT records generated successfully! Processed {custom_days_count} custom work day(s) based on OT Applied setting.',
    #                 'type': 'success',
    #                 'sticky': False,
    #             },
    #         }
    #     else:
    #         # Show warning if no records found
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'No Records Found',
    #                 'message': 'No attendance records found with OT hours in the specified date range.',
    #                 'type': 'warning',
    #                 'sticky': False,
    #             },
    #         }

    ###update code from ramjan time 2026

    def generate_ot_data_from_attendance(self):
        active_employees = self.env['hr.employee'].search([
            ('company_id', '=', self.company_id.id),
            ('contract_ids.state', '=', 'open'),
            ('ot_eligible', '=', True)
        ])

        # Get all custom work days for the company in the date range
        custom_work_days = self.env['custom.day.status'].search([
            ('company', '=', self.company_id.id),
            ('date_from', '<=', self.date_to),
            ('date_to', '>=', self.date_from),
            ('day_status', '=', 'work_day')
        ])

        # Create a set of custom work dates for quick lookup
        custom_work_dates = set()
        for custom_day in custom_work_days:
            # Create a range of dates for each custom day status record
            start = max(custom_day.date_from, self.date_from)
            end = min(custom_day.date_to, self.date_to)
            current = start
            while current <= end:
                custom_work_dates.add(current)
                current += timedelta(days=1)

        # Fetch attendance records with OT hours
        attendance_records = self.env['hr.attendance'].search([
            ('employee_id', 'in', active_employees.ids),
            ('check_in', '>=', self.date_from),
            ('check_out', '<=', self.date_to),
            ('ot_hour', '>', 0)
        ])

        if attendance_records:
            # Aggregate OT hours by employee
            ot_data = {}
            for attendance in attendance_records:
                employee_id = attendance.employee_id.id
                attendance_date = attendance.check_in.date()

                # Check if this date is a custom work day (using set for faster lookup)
                if attendance_date in custom_work_dates:
                    continue  # Custom work day তে OT 0

                # If not custom work day, add OT
                if employee_id not in ot_data:
                    ot_data[employee_id] = 0
                ot_data[employee_id] += attendance.ot_hour

            # Create or update a record in employee.ot for each employee
            for employee_id, total_ot_hour in ot_data.items():
                existing_ot_record = self.env['employee.ot'].search([
                    ('employee', '=', employee_id),
                    ('ot_date', '=', self.date_from),
                    ('ot_date_to', '=', self.date_to),
                ], limit=1)

                if existing_ot_record:
                    # Update the existing record
                    existing_ot_record.write({
                        'ot_hour': total_ot_hour,
                        'remarks': 'Updated from Attendance (Excluding Custom Work Days)',
                    })
                else:
                    # Create a new record
                    self.env['employee.ot'].create({
                        'employee_id': employee_id,
                        'employee': employee_id,
                        'ot_date': self.date_from,
                        'ot_date_to': self.date_to,
                        'ot_hour': total_ot_hour,
                        'remarks': 'Generated from Attendance (Excluding Custom Work Days)',
                    })

            # Show success notification with count
            custom_days_count = len(custom_work_dates)
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Success',
                    'message': f'OT records generated successfully! Excluded {custom_days_count} custom work day(s).',
                    'type': 'success',
                    'sticky': False,
                },
            }
        else:
            # Show warning if no records found
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'No Records Found',
                    'message': 'No attendance records found with OT hours in the specified date range.',
                    'type': 'warning',
                    'sticky': False,
                },
            }
### previous code

    # def generate_ot_data_from_attendance(self):
    #     active_employees = self.env['hr.employee'].search([
    #         ('company_id', '=', self.company_id.id),
    #         ('contract_ids.state', '=', 'open'),
    #         ('ot_eligible', '=', True)
    #     ])
    #     # Fetch attendance records with OT hours
    #     attendance_records = self.env['hr.attendance'].search([
    #         # ('employee_id.company_id', '=', self.company_id.id),  # Filter by company via employee_id
    #         ('employee_id', 'in', active_employees.ids),
    #         ('check_in', '>=', self.date_from),
    #         ('check_out', '<=', self.date_to),
    #         ('ot_hour', '>', 0)
    #     ])
    #
    #     if attendance_records:
    #         # Aggregate OT hours by employee
    #         ot_data = {}
    #         for attendance in attendance_records:
    #             employee_id = attendance.employee_id.id
    #             if employee_id not in ot_data:
    #                 ot_data[employee_id] = 0
    #             ot_data[employee_id] += attendance.ot_hour
    #
    #         # Create or update a record in employee.ot for each employee
    #         for employee_id, total_ot_hour in ot_data.items():
    #             existing_ot_record = self.env['employee.ot'].search([
    #                 ('employee', '=', employee_id),
    #                 ('ot_date', '=', self.date_from),
    #                 ('ot_date_to', '=', self.date_to),
    #             ], limit=1)
    #
    #             if existing_ot_record:
    #                 # Update the existing record
    #                 existing_ot_record.write({
    #                     'ot_hour': total_ot_hour,
    #                     'remarks': 'Updated from Attendance',
    #                 })
    #             else:
    #                 # Create a new record
    #                 self.env['employee.ot'].create({
    #                     'employee_id': employee_id,
    #                     'employee': employee_id,
    #                     'ot_date': self.date_from,
    #                     'ot_date_to': self.date_to,
    #                     'ot_hour': total_ot_hour,
    #                     'remarks': 'Generated from Attendance',
    #                 })
    #
    #         # Show success notification
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'Success',
    #                 'message': 'OT records have been successfully generated or updated!',
    #                 'type': 'success',
    #                 'sticky': False,
    #             },
    #         }
    #     else:
    #         # Show warning if no records found
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'No Records Found',
    #                 'message': 'No attendance records found with OT hours in the specified date range.',
    #                 'type': 'warning',
    #                 'sticky': False,
    #             },
    #         }
    #
