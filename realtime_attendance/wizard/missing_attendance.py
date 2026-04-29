from odoo import fields, models, api
import datetime
from datetime import datetime, date
from datetime import timedelta
import requests
from odoo.exceptions import ValidationError


class MissingAttendance(models.TransientModel):
    _name = 'missing.attendance'
    _description = "missing attendance generate support"

    date = fields.Date(string="Select Date")

    def _determine_shift(self, punch_time, employee):
        shift_assignment = self.env['work.shift.assign'].search([
            ('employee_shift_id', '=', employee.id),
            ('date_from', '<=', punch_time.date()),
            ('date_to', '>=', punch_time.date())
        ], limit=1)
        if not shift_assignment:
            return None, None, None
        shift = shift_assignment.shift_name
        shift_start_time = timedelta(hours=int(shift.shift_start_time), minutes=(shift.shift_start_time % 1) * 60)
        shift_end_time = timedelta(hours=int(shift.shift_end_time), minutes=(shift.shift_end_time % 1) * 60)
        shift_start = datetime.combine(punch_time.date(), datetime.min.time()) + shift_start_time
        shift_end = datetime.combine(punch_time.date(), datetime.min.time()) + shift_end_time
        if shift_end <= shift_start:
            shift_end += timedelta(days=1)
        return shift.shift_type, shift_start, shift_end

    # def _process_special_shift_attendance(self, employee, punch_time):
    #     shift_type, shift_start, shift_end = self._determine_shift(punch_time, employee)
    #     print(f"Shift Type: {shift_type}, Shift Start: {shift_start}, Shift End: {shift_end}, Punch time: {punch_time}")
    #
    #     if not shift_type:
    #         print(f"No valid shift found for employee {employee.name} at {punch_time}")
    #         return
    #
    #     # Adjust shift times for cases where punch time is before shift start
    #     if punch_time < shift_start:
    #         shift_start -= timedelta(days=1)
    #         shift_end -= timedelta(days=1)
    #
    #     # Search for an existing attendance record for the employee
    #     existing_attendance = self.env['hr.attendance'].search([
    #         ('employee_id', '=', employee.id),
    #         ('check_in', '>=', shift_start - timedelta(days=1)),
    #         ('check_out', '<=', shift_end + timedelta(days=1)),
    #     ], limit=1)
    #
    #     print("existing_attendance ", existing_attendance)
    #     print("existing_attendance check_in ", existing_attendance.check_in)
    #     print("existing_attendance check_out ", existing_attendance.check_out)
    #
    #     # Determine the check-in time
    #     check_in_time = punch_time if (
    #             shift_start - timedelta(hours=1) <= punch_time <= shift_start + timedelta(hours=2)) else None
    #     print("check_in_time ", check_in_time)
    #
    #     # Determine the check-out time
    #     check_out_time = None
    #     if punch_time >= shift_start + timedelta(hours=1) and punch_time <= shift_end + timedelta(hours=4):
    #         check_out_time = punch_time
    #     elif existing_attendance and punch_time >= shift_end - timedelta(hours=1):
    #         check_out_time = punch_time
    #
    #     print("check_out_time ", check_out_time)
    #
    #     # Create or update the attendance record based on the determined check-in and check-out times
    #     if check_in_time or check_out_time:
    #         if not existing_attendance:
    #             self.env['hr.attendance'].create({
    #                 'employee_id': employee.id,
    #                 'check_in': check_in_time or punch_time,
    #                 'check_out': check_out_time or punch_time,
    #             })
    #         else:
    #             if check_in_time and (
    #                     existing_attendance.check_in is None or punch_time < existing_attendance.check_in):
    #                 existing_attendance.write({'check_in': punch_time})
    #             # Only update check-out if a valid check-out time is found
    #             if check_out_time:
    #                 if existing_attendance.check_in and (existing_attendance.check_out is None or punch_time > existing_attendance.check_out):
    #                     print("Updating check_out time")
    #                     existing_attendance.write({'custom_check_out': punch_time - timedelta(hours=6)})
    #                 elif not existing_attendance.check_in:  # Ensure check-out is not set without check-in
    #                     print(f"Check-out time {check_out_time} found but check-in is not set for employee {employee.name}")
    #     else:
    #         print(f"Punch time {punch_time} is outside the shift range {shift_start} to {shift_end}")
    #
    #     print(f"Updated attendance for employee {employee.name}: {existing_attendance}")

    def _process_special_shift_attendance(self, employee, punch_time):
        shift_type, shift_start, shift_end = self._determine_shift(punch_time, employee)
        print(f"Shift Type: {shift_type}, Shift Start: {shift_start}, Shift End: {shift_end}, Punch time: {punch_time}")

        if not shift_type:
            print(f"No valid shift found for employee {employee.name} at {punch_time}")
            return
        # Adjust shift times for cases where punch time is before shift start
        if punch_time < shift_start:
            shift_start -= timedelta(days=1)
            print("shift_start", shift_start)
            shift_end -= timedelta(days=1)

        # Determine the check-in time
        check_in_time = punch_time if (
                shift_start - timedelta(hours=1) <= punch_time <= shift_start + timedelta(hours=2)) else None
        # check_in_time = None
        # if punch_time < shift_start:
        #     check_in_time = punch_time
        # print("check_in_time ", check_in_time)

        # Determine the check-out time
        check_out_time = None
        if punch_time >= shift_start + timedelta(hours=1) and punch_time <= shift_end + timedelta(hours=4):
            check_out_time = punch_time
        elif punch_time >= shift_end - timedelta(hours=1):
            check_out_time = punch_time
        print("check_out_time ", check_out_time)

        # If punch time is close to shift start and no existing record, create a new attendance record
        if check_in_time:
            existing_attendance = self.env['hr.attendance'].search([
                ('employee_id', '=', employee.id),
                ('check_in', '>=', shift_start.date()),
                # ('check_out', '<=', shift_end.date() + timedelta(days=1)),
            ], limit=1)

            if not existing_attendance:
                self.env['hr.attendance'].create({
                    'employee_id': employee.id,
                    'check_in': check_in_time,
                    'check_out': check_out_time or punch_time,
                })
                print(f"Created new attendance record for employee {employee.name} with check_in {check_in_time} and check_out {check_out_time or punch_time}")
                return
        # Search for an existing attendance record for the employee
        existing_attendance = self.env['hr.attendance'].search([
            ('employee_id', '=', employee.id),
            ('check_in', '>=', shift_start - timedelta(days=1)),
            ('check_out', '<=', shift_end + timedelta(days=1)),
        ], limit=1)
        print("existing_attendance ", existing_attendance)

        # Create or update the attendance record based on the determined check-in and check-out times
        if check_in_time and (
                existing_attendance.check_in is None or punch_time < existing_attendance.check_in):
            existing_attendance.write({'check_in': punch_time})
        # Only update check-out if a valid check-out time is found
        if check_out_time:
            if existing_attendance.check_in and (
                    existing_attendance.check_out is None or punch_time > existing_attendance.check_out):
                print("Updating check_out time")
                existing_attendance.write({'custom_check_out': punch_time - timedelta(hours=6), 'check_out': punch_time})
            elif not existing_attendance.check_in:  # Ensure check-out is not set without check-in
                print(
                    f"Check-out time {check_out_time} found but check-in is not set for employee {employee.name}")
        print(f"Updated attendance for employee {employee.name}: {existing_attendance}")

    @api.model
    def get_biotime_data_missing(self, select_date):
        api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
        username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
        password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')
        base_url = api_url

        # Ensure that a date is selected
        if not select_date:
            raise ValidationError("Please select a date.")

        # Calculate the start_time and end_time for the API call
        end_time = select_date + timedelta(days=1)

        # Format start_time and end_time as required by the API
        start_time_str = select_date.strftime("%Y-%m-%d")
        end_time_str = end_time.strftime("%Y-%m-%d")

        data_url = f'{base_url}/iclock/api/transactions/?start_time={start_time_str}&end_time={end_time_str}'
        print("select date", select_date)
        print("end date", end_time_str)
        # Fetch data from all pages
        all_attendance = []
        while data_url:
            response = requests.get(data_url, auth=(username, password))
            attendance_data = response.json()
            print("attendance_data ", attendance_data)
            if "data" not in attendance_data:
                raise ValidationError("Unexpected API response structure: 'data' key not found.")

            today_attendance = [
                att for att in attendance_data["data"]
                if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == select_date
            ]
            all_attendance.extend(today_attendance)
            data_url = attendance_data.get("next")
        # Process attendance data and create/update hr.attendance records
        for attendance in all_attendance:
            emp_code = attendance["emp_code"]
            punch_time = datetime.strptime(attendance["punch_time"], "%Y-%m-%d %H:%M:%S")

            # Find the employee based on emp_code
            employee = self.env['hr.employee'].search(['|',  # OR অপারেটর
                ('empployee_id', '=', emp_code),
                ('employee_id_serial', '=', emp_code)], limit=1)
            if not employee:
                # Handle the case when the employee is not found (optional)
                print("Employee not found for emp_code:", emp_code)
                continue  # Skip this attendance record and proceed to the next one
            if employee.employee_shift:
                self._process_special_shift_attendance(employee, punch_time)
            else:
                # Find the attendance record for the current date and employee
                existing_attendance = self.env['hr.attendance'].search([
                    ('employee_id', '=', employee.id),
                    ('check_in', '>=', select_date),
                    ('check_in', '<', end_time),
                ], limit=1)

                print("existing_attendance", existing_attendance, punch_time)
                print("existing_attendance check in time =============", existing_attendance.check_in)
                # Create or update the attendance record
                if not existing_attendance:
                    self.env['hr.attendance'].create({
                        'employee_id': employee.id,
                        # 'check_in': punch_time - timedelta(hours=6),
                        # 'check_out': punch_time - timedelta(hours=6),
                        'check_in': punch_time,
                        'check_out': punch_time,
                    })
                elif punch_time > existing_attendance.check_in:
                    # existing_attendance.write({'check_out': punch_time - timedelta(hours=6)})
                    existing_attendance.write({'custom_check_out': punch_time - timedelta(hours=6)})

    def trigger_get_biotime_data_missing(self):
        # Pass the selected date from the wizard to the button's action
        self.get_biotime_data_missing(self.date)
