from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
import requests
import logging
import pytz
_logger = logging.getLogger(__name__)


class MissingAttendanceRange(models.TransientModel):
    _name = 'missing.attendance.range'
    _description = "Missing Attendance Generate Support for Date Range"

    employee_ids = fields.Many2many(
        'hr.employee',
        string="Employees",
        required=True
    )
    start_date = fields.Date(
        string="Start Date",
        required=True,
        default=fields.Date.context_today
    )
    end_date = fields.Date(
        string="End Date",
        required=True,
        default=fields.Date.context_today
    )

    # ----------------------------
    # Helper functions
    # ----------------------------
    def float_to_datetime(self, base_date, float_hour):
        """Convert float like 9.50 → datetime(09:30)"""
        hours = int(float_hour)
        minutes = int(round((float_hour % 1) * 60))
        return datetime.combine(base_date, datetime.min.time()) + timedelta(hours=hours, minutes=minutes)

    def get_employee_shift(self, employee, punch_dt):
        """
        Returns the assigned shift object for the employee for the given date.
        """
        ShiftAssign = self.env['work.shift.assign']
        assign = ShiftAssign.search([
            ('employee_shift_id', '=', employee.id),
            ('date_from', '<=', punch_dt.date()),
            ('date_to', '>=', punch_dt.date()),
        ], limit=1)
        if not assign:
            _logger.info(f"No shift found for {employee.name} on {punch_dt.date()}")
            return None
        return assign.shift_name  # <-- returns employee.work.shift object

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date > record.end_date:
                raise ValidationError("Start date cannot be after end date.")

    def _determine_shift(self, punch_time, employee):
        """Determine shift for employee at given punch time"""
        shift_assignment = self.env['work.shift.assign'].search([
            ('employee_shift_id', '=', employee.id),
            ('date_from', '<=', punch_time.date()),
            ('date_to', '>=', punch_time.date())
        ], limit=1)

        if not shift_assignment:
            return None, None, None

        shift = shift_assignment.shift_name
        shift_start_time = timedelta(
            hours=int(shift.shift_start_time),
            minutes=(shift.shift_start_time % 1) * 60
        )
        shift_end_time = timedelta(
            hours=int(shift.shift_end_time),
            minutes=(shift.shift_end_time % 1) * 60
        )

        shift_start = datetime.combine(punch_time.date(), datetime.min.time()) + shift_start_time
        shift_end = datetime.combine(punch_time.date(), datetime.min.time()) + shift_end_time

        if shift_end <= shift_start:
            shift_end += timedelta(days=1)

        return shift.shift_type, shift_start, shift_end

    def _process_special_shift_attendance(self, employee, punch_time):
        """Process attendance for employees with special shifts"""
        shift_type, shift_start, shift_end = self._determine_shift(punch_time, employee)
        _logger.info(
            f"Shift Type: {shift_type}, Shift Start: {shift_start}, Shift End: {shift_end}, Punch time: {punch_time}")

        if not shift_type:
            _logger.warning(f"No valid shift found for employee {employee.name} at {punch_time}")
            return

        # Adjust shift times for cases where punch time is before shift start
        if punch_time < shift_start:
            shift_start -= timedelta(days=1)
            shift_end -= timedelta(days=1)

        # Determine the check-in time
        check_in_time = punch_time if (
                shift_start - timedelta(hours=1) <= punch_time <= shift_start + timedelta(hours=2)
        ) else None

        # Determine the check-out time
        check_out_time = None
        if punch_time >= shift_start + timedelta(hours=1) and punch_time <= shift_end + timedelta(hours=4):
            check_out_time = punch_time
        elif punch_time >= shift_end - timedelta(hours=1):
            check_out_time = punch_time

        _logger.info(f"check_in_time: {check_in_time}, check_out_time: {check_out_time}")

        # If punch time is close to shift start and no existing record, create a new attendance record
        if check_in_time:
            existing_attendance = self.env['hr.attendance'].search([
                ('employee_id', '=', employee.id),
                ('check_in', '>=', shift_start.date()),
            ], limit=1)

            if not existing_attendance:
                attendance_record = self.env['hr.attendance'].create({
                    'employee_id': employee.id,
                    'check_in': check_in_time,
                    'check_out': check_out_time or punch_time,
                })
                _logger.info(
                    f"Created new attendance record for employee {employee.name} with check_in {check_in_time} and check_out {check_out_time or punch_time}")
                return attendance_record

        # Search for an existing attendance record for the employee
        existing_attendance = self.env['hr.attendance'].search([
            ('employee_id', '=', employee.id),
            ('check_in', '>=', shift_start - timedelta(days=1)),
            ('check_out', '<=', shift_end + timedelta(days=1)),
        ], limit=1)

        # Create or update the attendance record
        if check_in_time:
            if not existing_attendance:
                existing_attendance = self.env['hr.attendance'].create({
                    'employee_id': employee.id,
                    'check_in': check_in_time,
                })
            elif existing_attendance.check_in is None or punch_time < existing_attendance.check_in:
                existing_attendance.write({'check_in': punch_time})

        # Only update check-out if a valid check-out time is found
        if check_out_time and existing_attendance:
            if existing_attendance.check_in:
                if existing_attendance.check_out is None or punch_time > existing_attendance.check_out:
                    _logger.info("Updating check_out time")
                    existing_attendance.write({
                        'custom_check_out': punch_time - timedelta(hours=6),
                        'check_out': punch_time
                    })
            else:
                _logger.warning(
                    f"Check-out time {check_out_time} found but check-in is not set for employee {employee.name}")

        _logger.info(f"Updated attendance for employee {employee.name}: {existing_attendance}")
        return existing_attendance

    def _process_regular_attendance(self, employee, punch_time, select_date):
        """Process attendance for employees without special shifts"""
        # Calculate date range for search
        start_datetime = datetime.combine(select_date, datetime.min.time())
        end_datetime = datetime.combine(select_date + timedelta(days=1), datetime.min.time())

        # Find the attendance record for the current date and employee
        existing_attendance = self.env['hr.attendance'].search([
            ('employee_id', '=', employee.id),
            ('check_in', '>=', start_datetime),
            ('check_in', '<', end_datetime),
        ], limit=1)

        _logger.info(f"existing_attendance: {existing_attendance}, punch_time: {punch_time}")

        # Create or update the attendance record
        if not existing_attendance:
            attendance_record = self.env['hr.attendance'].create({
                'employee_id': employee.id,
                'check_in': punch_time,
                'check_out': punch_time ,
                'custom_check_out': punch_time - timedelta(hours=6),
            })
            _logger.info(f"Created new attendance for employee {employee.name}")
            return attendance_record
        else:
            if punch_time > existing_attendance.check_in:
                existing_attendance.write({
                    'custom_check_out': punch_time - timedelta(hours=6),
                    'check_out': punch_time
                })
                _logger.info(f"Updated check_out for employee {employee.name}")
            return existing_attendance

    # def _fetch_attendance_data_for_employee(self, employee, select_date):
    #     """Fetch attendance data from BioTime API for a specific employee and date"""
    #     api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
    #     username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
    #     password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')
    #
    #     if not api_url or not username or not password:
    #         raise ValidationError("BioTime API configuration is missing. Please check system parameters.")
    #
    #     if not select_date:
    #         raise ValidationError("Please select a date.")
    #
    #     # Calculate the end date for API call (next day)
    #     end_date = select_date + timedelta(days=1)
    #
    #     # Format dates for API
    #     start_time_str = select_date.strftime("%Y-%m-%d")
    #     end_time_str = end_date.strftime("%Y-%m-%d")
    #     emp_code = employee.employee_id_serial or employee.empployee_id
    #
    #     if not emp_code:
    #         _logger.warning(f"Employee {employee.name} has no employee_id_serial code")
    #         return []
    #
    #     # Build API URL with employee code
    #     data_url = f'{api_url}/iclock/api/transactions/?start_time={start_time_str}&end_time={end_time_str}&emp_code={emp_code}'
    #     _logger.info(f"Fetching data for employee {emp_code} on {select_date}")
    #     _logger.info(f"API URL: {data_url}")
    #
    #     all_attendance = []
    #     current_url = data_url
    #
    #     try:
    #         while current_url:
    #             response = requests.get(current_url, auth=(username, password), timeout=30)
    #             response.raise_for_status()
    #             attendance_data = response.json()
    #
    #             if "data" not in attendance_data:
    #                 _logger.warning(f"Unexpected API response structure for employee {emp_code}: 'data' key not found")
    #                 break
    #
    #             # Filter attendance for the specific date
    #             today_attendance = [
    #                 att for att in attendance_data["data"]
    #                 if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == select_date
    #             ]
    #             all_attendance.extend(today_attendance)
    #
    #             # Check for next page
    #             current_url = attendance_data.get("next")
    #             if current_url and not current_url.startswith('http'):
    #                 current_url = f"{api_url}{current_url}"
    #
    #         _logger.info(f"Found {len(all_attendance)} attendance records for employee {emp_code} on {select_date}")
    #
    #     except requests.exceptions.RequestException as e:
    #         _logger.error(f"Error fetching data from API for employee {emp_code}: {str(e)}")
    #         raise ValidationError(f"Error fetching data from API: {str(e)}")
    #     except ValueError as e:
    #         _logger.error(f"Error parsing API response for employee {emp_code}: {str(e)}")
    #         raise ValidationError(f"Error parsing API response: {str(e)}")
    #     except Exception as e:
    #         _logger.error(f"Unexpected error for employee {emp_code}: {str(e)}")
    #         raise
    #
    #     return all_attendance

    def _fetch_attendance_data_for_employee(self, employee, select_date):
        """Fetch attendance data from BioTime API for a specific employee and date"""
        api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
        username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
        password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')

        if not api_url or not username or not password:
            raise ValidationError("BioTime API configuration is missing. Please check system parameters.")

        if not select_date:
            raise ValidationError("Please select a date.")

        # Calculate the end date for API call (next day)
        end_date = select_date + timedelta(days=1)

        # Format dates for API
        start_time_str = select_date.strftime("%Y-%m-%d")
        end_time_str = end_date.strftime("%Y-%m-%d")

        # Get both possible employee codes
        emp_code_primary = employee.employee_id_serial
        emp_code_secondary = employee.empployee_id

        # Create a list of unique codes (excluding None/False/empty)
        emp_codes_to_try = []
        if emp_code_primary:
            emp_codes_to_try.append(emp_code_primary)
        if emp_code_secondary and emp_code_secondary != emp_code_primary:
            emp_codes_to_try.append(emp_code_secondary)

        if not emp_codes_to_try:
            _logger.warning(f"Employee {employee.name} has no employee code in either field")
            return []

        all_attendance = []

        # Try each employee code
        for emp_code in emp_codes_to_try:
            _logger.info(f"Trying emp_code: {emp_code} for employee {employee.name}")

            # Build API URL with employee code
            data_url = f'{api_url}/iclock/api/transactions/?start_time={start_time_str}&end_time={end_time_str}&emp_code={emp_code}'
            _logger.info(f"API URL: {data_url}")

            current_url = data_url

            try:
                while current_url:
                    response = requests.get(current_url, auth=(username, password), timeout=30)
                    response.raise_for_status()
                    attendance_data = response.json()

                    if "data" not in attendance_data:
                        _logger.warning(
                            f"Unexpected API response structure for emp_code {emp_code}: 'data' key not found")
                        break

                    # Filter attendance for the specific date
                    today_attendance = [
                        att for att in attendance_data["data"]
                        if datetime.strptime(att["punch_time"], "%Y-%m-%d %H:%M:%S").date() == select_date
                    ]

                    if today_attendance:
                        _logger.info(f"Found {len(today_attendance)} records for emp_code {emp_code}")
                        all_attendance.extend(today_attendance)
                        # If found records with this code, no need to try other codes
                        break
                    else:
                        _logger.info(f"No records found for emp_code {emp_code}")

                    # Check for next page
                    current_url = attendance_data.get("next")
                    if current_url and not current_url.startswith('http'):
                        current_url = f"{api_url}{current_url}"

            except requests.exceptions.RequestException as e:
                _logger.error(f"Error fetching data from API for emp_code {emp_code}: {str(e)}")
                continue  # Try next emp_code if available
            except ValueError as e:
                _logger.error(f"Error parsing API response for emp_code {emp_code}: {str(e)}")
                continue
            except Exception as e:
                _logger.error(f"Unexpected error for emp_code {emp_code}: {str(e)}")
                continue

        _logger.info(
            f"Total {len(all_attendance)} attendance records found for employee {employee.name} on {select_date}")
        return all_attendance

    def get_biotime_data_for_employee_range(self):
        """Main function to get BioTime data for selected employees and date range"""
        self.ensure_one()

        if not self.employee_ids:
            raise ValidationError("Please select at least one employee.")

        if not self.start_date or not self.end_date:
            raise ValidationError("Please select both start and end dates.")

        _logger.info(
            f"Processing attendance for {len(self.employee_ids)} employees from {self.start_date} to {self.end_date}")

        total_records_processed = 0
        total_employees_processed = 0
        errors = []

        # Process each employee
        for employee in self.employee_ids:
            _logger.info(f"Processing employee: {employee.name} ({employee.employee_id_serial})")
            employee_records = 0

            try:
                # Process each date in the range for this employee
                current_date = self.start_date
                while current_date <= self.end_date:
                    _logger.info(f"Processing date: {current_date} for employee {employee.name}")

                    try:
                        # Fetch attendance data from API for this employee and date
                        attendance_data = self._fetch_attendance_data_for_employee(employee, current_date)

                        # Process each attendance record
                        for attendance in attendance_data:
                            punch_time_str = attendance.get("punch_time")
                            emp_code = attendance.get("emp_code")

                            if not punch_time_str:
                                continue

                            punch_time = datetime.strptime(punch_time_str, "%Y-%m-%d %H:%M:%S")

                            # Process based on shift type
                            if employee.employee_shift:
                                self._process_special_shift_attendance(employee, punch_time)
                            else:
                                self._process_regular_attendance(employee, punch_time, current_date)

                            employee_records += 1
                            total_records_processed += 1

                    except Exception as e:
                        error_msg = f"Error processing date {current_date} for employee {employee.name}: {str(e)}"
                        _logger.error(error_msg)
                        errors.append(error_msg)
                        # Continue with next date even if one fails

                    # Move to next date
                    current_date += timedelta(days=1)

                if employee_records > 0:
                    total_employees_processed += 1
                    _logger.info(f"Processed {employee_records} records for employee {employee.name}")
                else:
                    _logger.warning(
                        f"No attendance records found for employee {employee.name} in the specified date range")

            except Exception as e:
                error_msg = f"Error processing employee {employee.name}: {str(e)}"
                _logger.error(error_msg)
                errors.append(error_msg)
                continue

        # Prepare result message
        success_message = f"""
        Attendance Update Complete!

        • Employees selected: {len(self.employee_ids)}
        • Employees processed: {total_employees_processed}
        • Date range: {self.start_date} to {self.end_date}
        • Total records processed: {total_records_processed}
        """

        if errors:
            success_message += f"\n\nErrors encountered ({len(errors)}):\n" + "\n".join(
                errors[:5])  # Show first 5 errors
            if len(errors) > 5:
                success_message += f"\n... and {len(errors) - 5} more errors"

        # Return success message
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Attendance Update Complete',
                'message': success_message,
                'type': 'success' if not errors else 'warning',
                'sticky': True,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }

    def trigger_get_biotime_data_for_range(self):
        """Trigger function for the wizard button"""
        return self.get_biotime_data_for_employee_range()

    # def _fetch_attendance_data_for_employee_shift(self, employee, date):
    #     """
    #     Fetch punch data from Biotime API for a given employee and date
    #     Returns list of dicts: [{'punch_time': '2025-11-01 06:10:20', 'emp_code': 'BAY0547'}, ...]
    #     """
    #     api_url = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.api_url')
    #     username = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.username')
    #     password = self.env['ir.config_parameter'].sudo().get_param('realtime_attendance.password')
    #
    #     start_time = datetime.combine(date, datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S")
    #     end_time = (datetime.combine(date, datetime.max.time())).strftime("%Y-%m-%d %H:%M:%S")
    #
    #     url = f"{api_url}/iclock/api/transactions/?start_time={start_time}&end_time={end_time}"
    #     print("url---------", url)
    #     all_punches = []
    #
    #     while url:
    #         res = requests.get(url, auth=(username, password))
    #         data = res.json()
    #         for rec in data.get('data', []):
    #             if str(rec['emp_code']) == str(employee.employee_id_serial):
    #                 all_punches.append({
    #                     'punch_time': rec['punch_time'],
    #                     'emp_code': rec['emp_code'],
    #                 })
    #         url = data.get('next')
    #     print("all_punches========", all_punches)
    #     return all_punches

    def get_biotime_data_for_employee_range_shift(self):
        """
        Final corrected shift-aware attendance generator.
        - Uses emp_shift.cross_day
        - Uses a pre/post window to capture early/late punches
        - shift_start/shift_end are actual first/last punch inside the window
        """
        # put these at top of your wizard class (you already have float_to_datetime & get_employee_shift)
        PRE_WINDOW_HOURS = 2  # allow punches this many hours before scheduled start (adjustable)
        POST_WINDOW_HOURS = 4  # allow punches this many hours after scheduled end (adjustable)
        Attendance = self.env['hr.attendance']
        tz = pytz.timezone("Asia/Dhaka")
        total = 0

        for employee in self.employee_ids:
            current_date = self.start_date
            while current_date <= self.end_date:
                # 1) Get assigned shift for this employee on this date
                emp_shift = self.get_employee_shift(employee, datetime.combine(current_date, datetime.min.time()))
                if not emp_shift:
                    _logger.info("No shift assignment for %s on %s", employee.name, current_date)
                    current_date += timedelta(days=1)
                    continue

                # 2) build scheduled datetimes
                scheduled_start = self.float_to_datetime(current_date, emp_shift.shift_start_time)
                scheduled_end = self.float_to_datetime(current_date, emp_shift.shift_end_time)
                if emp_shift.cross_day:
                    scheduled_end = scheduled_end + timedelta(days=1)

                # 3) build capture window with pre/post buffers
                window_start = scheduled_start - timedelta(hours=PRE_WINDOW_HOURS)
                window_end = scheduled_end + timedelta(hours=POST_WINDOW_HOURS)

                # 4) fetch punches: current day and next day (to cover cross-day)
                punches = []
                try:
                    today_raw = self._fetch_attendance_data_for_employee(employee, current_date)
                    punches += [datetime.strptime(p['punch_time'], "%Y-%m-%d %H:%M:%S") for p in today_raw]
                except Exception as e:
                    _logger.exception("Error fetching punches for %s on %s: %s", employee.name, current_date, e)

                # fetch next-day too (safe even for non cross-day; we'll filter)
                try:
                    next_raw = self._fetch_attendance_data_for_employee(employee, current_date + timedelta(days=1))
                    punches += [datetime.strptime(p['punch_time'], "%Y-%m-%d %H:%M:%S") for p in next_raw]
                except Exception as e:
                    _logger.exception("Error fetching punches (next day) for %s on %s: %s", employee.name, current_date,
                                      e)

                punches = sorted(set(punches))  # unique & sorted
                _logger.info("Collected %s punches for %s around %s - %s", len(punches), employee.name, window_start,
                             window_end)

                # 5) filter punches that fall inside the capture window
                window_punches = [p for p in punches if window_start <= p <= window_end]
                if not window_punches:
                    _logger.info("No punches in window for %s on %s (window %s -> %s)", employee.name, current_date,
                                 window_start, window_end)
                    current_date += timedelta(days=1)
                    continue

                # 6) Determine check_in and check_out
                # For cross-day shift we want: first punch on/after approximately scheduled_start (or earlier within pre window)
                # But since we already filtered by window_start, take first and last inside window:
                check_in = window_punches[0]
                check_out = window_punches[-1]

                # Safety: if check_out < check_in (shouldn't happen) set check_out = check_in
                if check_out < check_in:
                    check_out = check_in

                _logger.info("For %s on %s found check_in=%s check_out=%s (scheduled %s-%s cross_day=%s)",
                             employee.name, current_date, check_in, check_out, scheduled_start, scheduled_end,
                             emp_shift.cross_day)

                # 7) create or update attendance record for this shift window
                # Search by employee and a check_in range that overlaps the scheduled_start to avoid duplicates
                existing = Attendance.search([
                    ('employee_id', '=', employee.id),
                    ('shift_present', '=', True),
                    ('shift_start', '>=', (scheduled_start - timedelta(hours=PRE_WINDOW_HOURS))),
                    ('shift_start', '<=', (scheduled_start + timedelta(hours=PRE_WINDOW_HOURS))),
                ], limit=1)

                if existing:
                    # update earliest check_in and latest check_out and shift_start/end
                    vals = {}
                    if not existing.check_in or check_in < existing.check_in:
                        vals['check_in'] = check_in
                    if not existing.check_out or check_out > existing.check_out:
                        vals['check_out'] = check_out
                    # shift_start/shift_end should reflect actual punches
                    if not existing.shift_start or check_in < existing.shift_start:
                        vals['shift_start'] = check_in
                    if not existing.shift_end or check_out > existing.shift_end:
                        vals['shift_end'] = check_out
                    vals['shift_present'] = True
                    if vals:
                        existing.write(vals)
                        _logger.info("Updated attendance for %s on %s: %s", employee.name, current_date, vals)
                else:
                    Attendance.create({
                        'employee_id': employee.id,
                        'check_in': check_in,
                        'check_out': check_out,
                        'shift_present': True,
                        'shift_start': check_in - timedelta(hours=6),
                        'shift_end': check_out - timedelta(hours=6),
                    })
                    _logger.info("Created attendance for %s on %s (check_in=%s check_out=%s)", employee.name,
                                 current_date, check_in, check_out)

                total += 1
                # next date
                current_date += timedelta(days=1)

        # Return notification
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': "Shift Attendance Updated",
                'message': f"Processed {total} shift attendance records.",
                'type': 'success',
                'sticky': True
            }
        }
    def trigger_get_biotime_data_for_range_and_shift_employee(self):
        """Button trigger"""
        return self.get_biotime_data_for_employee_range_shift()
