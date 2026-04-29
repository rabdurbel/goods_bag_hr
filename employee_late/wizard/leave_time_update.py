from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta
import logging
_logger = logging.getLogger(__name__)
import pytz

class LeaveTimeUpdate(models.TransientModel):
    _name = 'leave.time.update'
    _description = "Leave Time Update"

    start_date = fields.Date(string="Start Date", required=True)
    end_date = fields.Date(string="End Date", required=True)
    company_id = fields.Many2one('res.company', string="Company")

    def action_update_leave_time(self):
        """
        Action method called from the wizard button to update leave time
        """
        self.ensure_one()
        # Validate dates
        if self.start_date > self.end_date:
            raise UserError(_("End date must be greater than or equal to start date"))

        # Prepare domain for leave search
        domain = [
            ('request_date_from', '>=', self.start_date),
            ('request_date_to', '<=', self.end_date),
            ('request_unit_hours', '=', True),
            ('state', '=', 'validate')
        ]

        if self.company_id:
            domain.append(('employee_id.company_id', '=', self.company_id.id))

        # Get leave records
        leave_records = self.env['hr.leave'].search(domain)
        if not leave_records:
            raise UserError(_("No validated hourly leave records found for the selected criteria"))

        updated_count = 0
        error_count = 0
        processed_leaves = 0

        _logger.info("Found %d leave records to process", len(leave_records))

        # Process records
        for leave in leave_records:
            try:
                processed_leaves += 1
                # Get the employee and date range
                employee = leave.employee_id
                date_from = leave.request_date_from
                date_to = leave.request_date_to

                # Check if required fields are available
                if not employee or not date_from or not date_to or not leave.request_hour_to or not leave.request_hour_from:
                    _logger.warning("Skipping leave record %s due to missing required fields", leave.id)
                    continue

                _logger.info("Processing leave %s for employee %s from %s to %s with hour_from: %s, hour_to: %s",
                             leave.id, employee.name, date_from, date_to, leave.request_hour_from,
                             leave.request_hour_to)

                # Convert request_hour_from and request_hour_to to float
                try:
                    expected_hour_from = float(leave.request_hour_from)
                    expected_hour_to = float(leave.request_hour_to)
                except (ValueError, TypeError):
                    _logger.error("Cannot convert hour values to float for leave %s: from=%s, to=%s", leave.id,
                                  leave.request_hour_from, leave.request_hour_to)
                    error_count += 1
                    continue

                # Convert date fields to datetime for proper comparison
                start_datetime_str = fields.Datetime.to_string(datetime.combine(date_from, datetime.min.time()))
                end_datetime_str = fields.Datetime.to_string(datetime.combine(date_to, datetime.max.time()))

                # Search for attendances for this employee during the leave period
                attendance_domain = [
                    ('employee_id', '=', employee.id),
                    ('check_in', '>=', start_datetime_str),
                    ('check_out', '<=', end_datetime_str)
                ]

                attendances = self.env['hr.attendance'].search(attendance_domain)
                _logger.info("Found %d attendances for employee %s between %s and %s",
                             len(attendances), employee.name, date_from, date_to)

                if not attendances:
                    _logger.warning("No attendances found for employee %s in date range %s to %s",
                                    employee.name, date_from, date_to)
                    continue

                for attendance in attendances:
                    _logger.info(
                        "Processing attendance %s: check_in=%s, check_out=%s",
                        attendance.id, attendance.check_in, attendance.check_out)

                    if not attendance.check_in or not attendance.check_out:
                        _logger.warning("Attendance %s has missing check_in or check_out time, skipping", attendance.id)
                        continue

                    try:
                        check_in_dt = fields.Datetime.from_string(attendance.check_in)
                        check_out_dt = fields.Datetime.from_string(attendance.check_out)

                        # Create expected times in UTC (for regular fields)
                        expected_check_in_utc = check_in_dt.replace(
                            hour=int(expected_hour_from),
                            minute=int((expected_hour_from - int(expected_hour_from)) * 60),
                            second=0,
                            microsecond=0
                        )

                        expected_check_out_utc = check_out_dt.replace(
                            hour=int(expected_hour_to),
                            minute=int((expected_hour_to - int(expected_hour_to)) * 60),
                            second=0,
                            microsecond=0
                        )

                        # Create expected times for custom fields (adjust for UTC+6)
                        expected_check_in_custom = expected_check_in_utc - timedelta(hours=6)
                        expected_check_out_custom = expected_check_out_utc - timedelta(hours=6)

                        _logger.info(
                            "Current check_in: %s, Expected check_in (UTC): %s, Expected check_in (Custom): %s",
                            check_in_dt, expected_check_in_utc, expected_check_in_custom)
                        _logger.info(
                            "Current check_out: %s, Expected check_out (UTC): %s, Expected check_out (Custom): %s",
                            check_out_dt, expected_check_out_utc, expected_check_out_custom)

                        # Validate that check_out is after check_in
                        if expected_check_out_utc <= expected_check_in_utc:
                            _logger.warning(
                                "Cannot update attendance %s: check_out (%s) would be earlier than check_in (%s)",
                                attendance.id, expected_check_out_utc, expected_check_in_utc)
                            continue

                        # Prepare update values
                        update_values = {}
                        time_updated = False
                        check_in_updated = False
                        # Check if check_in time needs update (if employee checked in later than leave start)
                        if check_in_dt > expected_check_in_utc:
                            update_values['check_in'] = fields.Datetime.to_string(expected_check_in_utc)
                            time_updated = True
                            check_in_updated = True
                            _logger.info(
                                "Will update check_in time to: %s (employee checked in later than leave start)",
                                expected_check_in_utc)
                            # Only update custom_check_in if we're updating the regular check_in
                            if hasattr(attendance, 'custom_check_in'):
                                update_values['custom_check_in'] = fields.Datetime.to_string(expected_check_in_custom)
                                _logger.info("Will update custom_check_in time to: %s", expected_check_in_custom)

                        # Check if check_out time needs update (if employee checked out earlier than leave end)
                        if check_out_dt < expected_check_out_utc:
                            update_values['check_out'] = fields.Datetime.to_string(expected_check_out_utc)
                            time_updated = True
                            _logger.info(
                                "Will update check_out time to: %s (employee checked out earlier than leave end)",
                                expected_check_out_utc)
                            # Only update custom_check_out if we're updating the regular check_out
                            if hasattr(attendance, 'custom_check_out'):
                                update_values['custom_check_out'] = fields.Datetime.to_string(expected_check_out_custom)
                                _logger.info("Will update custom_check_out time to: %s", expected_check_out_custom)
                        # Update late_check_in to 0 if check_in was updated
                        if check_in_updated and hasattr(attendance, 'late_check_in'):
                            update_values['late_check_in'] = 0
                            _logger.info("Will update late_check_in field to 0")
                        # Update attendance_status field to 'leave' if it exists
                        if hasattr(attendance, 'attendance_status') and attendance.attendance_status != 'leave':
                            update_values['attendance_status'] = 'leave'
                            _logger.info("Will update attendance_status field to 'leave'")

                        # Update the attendance record if any changes are needed
                        if update_values:
                            try:
                                attendance.write(update_values)
                                updated_count += 1
                                if time_updated:
                                    _logger.info(
                                        "UPDATED attendance %s: times adjusted and attendance_status set to 'leave'",
                                        attendance.id)
                                else:
                                    _logger.info("UPDATED attendance %s: attendance_status set to 'leave'",
                                                 attendance.id)
                            except ValidationError as ve:
                                _logger.error("Validation error updating attendance %s: %s", attendance.id, str(ve))
                                error_count += 1
                        else:
                            _logger.info("NO UPDATE NEEDED for attendance %s: times and status are already correct",
                                         attendance.id)

                    except Exception as e:
                        _logger.error("Error processing attendance %s: %s", attendance.id, str(e), exc_info=True)
                        error_count += 1

            except Exception as e:
                error_count += 1
                _logger.error("Error updating leave time for record %s: %s", leave.id, str(e), exc_info=True)
                continue

        # Prepare notification message
        message = _('Processed %d leaves. %d attendance records have been updated.' % (processed_leaves, updated_count))
        if error_count > 0:
            message += _(' %d errors occurred during processing.' % error_count)

        _logger.info("Final result: %s", message)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Leave Time Update'),
                'message': message,
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }


    def action_update_travel_time(self):
        """
        Action method called from the wizard button to update travel time
        """
        self.ensure_one()
        # Validate dates
        if self.start_date > self.end_date:
            raise UserError(_("End date must be greater than or equal to start date"))

        # Prepare domain for travel line search
        domain = [
            ('travel_date', '>=', self.start_date),
            ('travel_date', '<=', self.end_date),
            ('travel_id.state', '=', 'validate')  # Check state through the related travel_id
        ]

        if self.company_id:
            # We need to check company through the travel_id -> company_id
            domain.append(('travel_id.company_id', '=', self.company_id.id))

        # Get travel line records
        travel_line_records = self.env['bay_hr_employee_travelling_line'].search(domain)
        if not travel_line_records:
            raise UserError(_("No validated travel line records found for the selected criteria"))

        updated_count = 0
        error_count = 0
        processed_travel_lines = 0

        _logger.info("Found %d travel line records to process", len(travel_line_records))

        # Process records
        for travel_line in travel_line_records:
            try:
                processed_travel_lines += 1

                # Get the travel record and employee
                travel = travel_line.travel_id
                employee = travel.employee_id
                travel_date = travel_line.travel_date
                expected_hour_from = travel_line.travel_time
                expected_hour_to = travel_line.travel_time_to

                _logger.info("Processing travel line %s for employee %s on %s with time_from: %s, time_to: %s",
                             travel_line.id, employee.name, travel_date, expected_hour_from, expected_hour_to)

                # Convert date field to datetime for proper comparison
                travel_datetime_str = fields.Datetime.to_string(datetime.combine(travel_date, datetime.min.time()))
                travel_datetime_end_str = fields.Datetime.to_string(datetime.combine(travel_date, datetime.max.time()))

                # Search for attendances for this employee on the travel date
                attendance_domain = [
                    ('employee_id', '=', employee.id),
                    ('check_in', '>=', travel_datetime_str),
                    ('check_out', '<=', travel_datetime_end_str)
                ]

                attendances = self.env['hr.attendance'].search(attendance_domain)
                _logger.info("Found %d attendances for employee %s on %s",
                             len(attendances), employee.name, travel_date)

                if not attendances:
                    _logger.warning("No attendances found for employee %s on date %s",
                                    employee.name, travel_date)
                    continue

                for attendance in attendances:
                    _logger.info(
                        "Processing attendance %s: check_in=%s, check_out=%s",
                        attendance.id, attendance.check_in, attendance.check_out)

                    if not attendance.check_in or not attendance.check_out:
                        _logger.warning("Attendance %s has missing check_in or check_out time, skipping", attendance.id)
                        continue

                    try:
                        check_in_dt = fields.Datetime.from_string(attendance.check_in)
                        check_out_dt = fields.Datetime.from_string(attendance.check_out)

                        # Create expected times in UTC (for regular fields)
                        expected_check_in_utc = check_in_dt.replace(
                            hour=int(expected_hour_from),
                            minute=int((expected_hour_from - int(expected_hour_from)) * 60),
                            second=0,
                            microsecond=0
                        )

                        expected_check_out_utc = check_out_dt.replace(
                            hour=int(expected_hour_to),
                            minute=int((expected_hour_to - int(expected_hour_to)) * 60),
                            second=0,
                            microsecond=0
                        )

                        # Create expected times for custom fields (adjust for UTC+6)
                        expected_check_in_custom = expected_check_in_utc - timedelta(hours=6)
                        expected_check_out_custom = expected_check_out_utc - timedelta(hours=6)

                        _logger.info(
                            "Current check_in: %s, Expected check_in (UTC): %s, Expected check_in (Custom): %s",
                            check_in_dt, expected_check_in_utc, expected_check_in_custom)
                        _logger.info(
                            "Current check_out: %s, Expected check_out (UTC): %s, Expected check_out (Custom): %s",
                            check_out_dt, expected_check_out_utc, expected_check_out_custom)

                        # Validate that check_out is after check_in
                        if expected_check_out_utc <= expected_check_in_utc:
                            _logger.warning(
                                "Cannot update attendance %s: check_out (%s) would be earlier than check_in (%s)",
                                attendance.id, expected_check_out_utc, expected_check_in_utc)
                            continue

                        # Prepare update values
                        update_values = {}
                        time_updated = False

                        # Check if check_in time needs update (if employee checked in later than travel start)
                        if check_in_dt > expected_check_in_utc:
                            update_values['check_in'] = fields.Datetime.to_string(expected_check_in_utc)
                            time_updated = True
                            _logger.info("Will update check_in time to: %s", expected_check_in_utc)
                            if hasattr(attendance, 'custom_check_in'):
                                update_values['custom_check_in'] = fields.Datetime.to_string(expected_check_in_custom)
                                _logger.info("Will update custom_check_in time to: %s", expected_check_in_custom)

                        # Check if check_out time needs update (if employee checked out earlier than travel end)
                        if check_out_dt < expected_check_out_utc:
                            update_values['check_out'] = fields.Datetime.to_string(expected_check_out_utc)
                            time_updated = True
                            _logger.info("Will update check_out time to: %s", expected_check_out_utc)
                            if hasattr(attendance, 'custom_check_out'):
                                update_values['custom_check_out'] = fields.Datetime.to_string(expected_check_out_custom)
                                _logger.info("Will update custom_check_out time to: %s", expected_check_out_custom)

                        # Update attendance_status field to 'travel' if it exists
                        if hasattr(attendance, 'attendance_status') and attendance.attendance_status != 'travel':
                            update_values['attendance_status'] = 'travel'
                            _logger.info("Will update attendance_status field to 'travel'")

                        # Update the attendance record if any changes are needed
                        if update_values:
                            try:
                                attendance.write(update_values)
                                updated_count += 1
                                if time_updated:
                                    _logger.info(
                                        "UPDATED attendance %s: times adjusted and attendance_status set to 'travel'",
                                        attendance.id)
                                else:
                                    _logger.info("UPDATED attendance %s: attendance_status set to 'travel'",
                                                 attendance.id)
                            except ValidationError as ve:
                                _logger.error("Validation error updating attendance %s: %s", attendance.id, str(ve))
                                error_count += 1
                        else:
                            _logger.info("NO UPDATE NEEDED for attendance %s: times and status are already correct",
                                         attendance.id)

                    except Exception as e:
                        _logger.error("Error processing attendance %s: %s", attendance.id, str(e), exc_info=True)
                        error_count += 1

            except Exception as e:
                error_count += 1
                _logger.error("Error updating travel time for line %s: %s", travel_line.id, str(e), exc_info=True)
                continue

        # Prepare notification message
        message = _('Processed %d travel lines. %d attendance records have been updated.' % (processed_travel_lines,
                                                                                             updated_count))
        if error_count > 0:
            message += _(' %d errors occurred during processing.' % error_count)

        _logger.info("Final result: %s", message)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Travel Time Update'),
                'message': message,
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }

    def action_fix_late_check_in(self):
        """
        Action method to fix late_check_in field for attendances where check_in time is 08:00 or earlier
        but late_check_in > 0 within the selected date range
        """
        self.ensure_one()
        # Validate dates
        if self.start_date > self.end_date:
            raise UserError(_("End date must be greater than or equal to start date"))

        # Convert date fields to datetime for proper comparison
        start_datetime_str = fields.Datetime.to_string(datetime.combine(self.start_date, datetime.min.time()))
        end_datetime_str = fields.Datetime.to_string(datetime.combine(self.end_date, datetime.max.time()))

        # Prepare domain for attendance search
        domain = [
            ('check_in', '>=', start_datetime_str),
            ('check_in', '<=', end_datetime_str),
            ('late_check_in', '>', 0)
        ]

        if self.company_id:
            domain.append(('employee_id.company_id', '=', self.company_id.id))

        # Get attendance records
        attendance_records = self.env['hr.attendance'].search(domain)
        if not attendance_records:
            raise UserError(_("No attendance records found with late_check_in > 0 for the selected criteria"))

        updated_count = 0
        error_count = 0
        processed_attendances = 0

        _logger.info("Found %d attendance records with late_check_in > 0 to process", len(attendance_records))

        # Process records
        for attendance in attendance_records:
            try:
                processed_attendances += 1

                if not attendance.check_in:
                    _logger.warning("Skipping attendance record %s due to missing check_in time", attendance.id)
                    continue

                _logger.info("Processing attendance %s for employee %s: check_in=%s, late_check_in=%s",
                             attendance.id, attendance.employee_id.name, attendance.check_in, attendance.late_check_in)

                # Parse check_in time
                check_in_dt = fields.Datetime.from_string(attendance.check_in)

                # Debug logging to see exact time components
                _logger.info("Debug - Attendance %s: hour=%s, minute=%s, second=%s",
                             attendance.id, check_in_dt.hour, check_in_dt.minute, check_in_dt.second)

                print("Debug info:===========================================", check_in_dt)
                print(f"Debug - Hour: {check_in_dt.hour}, Minute: {check_in_dt.minute}, Second: {check_in_dt.second}")

                # Check if check_in time is 08:00 or earlier (before 08:01)
                # This includes times like 07:00, 07:30, 07:59, 08:00, etc.
                if check_in_dt.hour < 8 or (check_in_dt.hour == 8 and check_in_dt.minute == 0):
                    # Update late_check_in to 0
                    try:
                        attendance.write({'late_check_in': 0})
                        updated_count += 1
                        _logger.info(
                            "UPDATED attendance %s: late_check_in set to 0 (check_in time is %s:%s which is 08:00 or earlier)",
                            attendance.id, check_in_dt.hour, check_in_dt.minute)
                    except ValidationError as ve:
                        _logger.error("Validation error updating attendance %s: %s", attendance.id, str(ve))
                        error_count += 1
                    except Exception as e:
                        _logger.error("Error updating attendance %s: %s", attendance.id, str(e))
                        error_count += 1
                else:
                    _logger.info("SKIPPED attendance %s: check_in time is %s:%s (after 08:00)",
                                 attendance.id, check_in_dt.hour, check_in_dt.minute)

            except Exception as e:
                error_count += 1
                _logger.error("Error processing attendance record %s: %s", attendance.id, str(e), exc_info=True)
                continue

        # Prepare notification message
        message = _('Processed %d attendances. %d records have been updated (late_check_in set to 0).' %
                    (processed_attendances, updated_count))
        if error_count > 0:
            message += _(' %d errors occurred during processing.' % error_count)

        _logger.info("Final result for late_check_in fix: %s", message)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Late Check-In Fix'),
                'message': message,
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }

    def action_revert_late_check_in(self):
        """
        Action method to revert late_check_in values based on the original business logic
        for attendances with attendance_status == 'device' within the selected date range
        """
        self.ensure_one()
        # Validate dates
        if self.start_date > self.end_date:
            raise UserError(_("End date must be greater than or equal to start date"))

        # Convert date fields to datetime for proper comparison
        start_datetime_str = fields.Datetime.to_string(datetime.combine(self.start_date, datetime.min.time()))
        end_datetime_str = fields.Datetime.to_string(datetime.combine(self.end_date, datetime.max.time()))

        # Prepare domain for attendance search - get attendances with attendance_status == 'device'
        domain = [
            ('check_in', '>=', start_datetime_str),
            ('check_in', '<=', end_datetime_str),
            ('attendance_status', '=', 'device')
        ]

        if self.company_id:
            domain.append(('employee_id.company_id', '=', self.company_id.id))

        # Get attendance records
        attendance_records = self.env['hr.attendance'].search(domain)
        if not attendance_records:
            raise UserError(
                _("No attendance records found with attendance_status = 'device' for the selected criteria"))

        updated_count = 0
        error_count = 0
        processed_attendances = 0

        _logger.info(
            "Found %d attendance records with attendance_status='device' to process for late_check_in recalculation",
            len(attendance_records))

        # Process records
        for attendance in attendance_records:
            try:
                processed_attendances += 1

                if not attendance.check_in:
                    _logger.warning("Skipping attendance record %s due to missing check_in time", attendance.id)
                    continue

                _logger.info(
                    "Processing attendance %s for employee %s: check_in=%s, current late_check_in=%s, attendance_status=%s",
                    attendance.id, attendance.employee_id.name, attendance.check_in, attendance.late_check_in,
                    attendance.attendance_status)

                # Recalculate late_check_in based on the original business logic
                try:
                    # Get the original calculated late_check_in value
                    original_late_check_in = self._calculate_late_check_in(attendance)

                    # Only update if the value has changed
                    if attendance.late_check_in != original_late_check_in:
                        attendance.write({'late_check_in': original_late_check_in})
                        updated_count += 1
                        _logger.info("UPDATED attendance %s: late_check_in recalculated from %s to %s",
                                     attendance.id, attendance.late_check_in, original_late_check_in)
                    else:
                        _logger.info("NO CHANGE attendance %s: late_check_in is already correct (%s)",
                                     attendance.id, original_late_check_in)

                except ValidationError as ve:
                    _logger.error("Validation error updating attendance %s: %s", attendance.id, str(ve))
                    error_count += 1
                except Exception as e:
                    _logger.error("Error updating attendance %s: %s", attendance.id, str(e))
                    error_count += 1

            except Exception as e:
                error_count += 1
                _logger.error("Error processing attendance record %s: %s", attendance.id, str(e), exc_info=True)
                continue

        # Prepare notification message
        message = _('Processed %d device attendances. %d records have been updated with correct late_check_in values.' %
                    (processed_attendances, updated_count))
        if error_count > 0:
            message += _(' %d errors occurred during processing.' % error_count)

        _logger.info("Final result for late_check_in revert: %s", message)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Late Check-In Revert'),
                'message': message,
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }

    def _calculate_late_check_in(self, attendance):
        """
        Calculate late_check_in based on the original business logic
        This replicates the logic from get_late_minutes function for device attendances
        """
        rec = attendance
        late_check_in = 0.0

        # Only calculate for device attendances with check_in time
        if not rec.check_in or rec.emp_status == 'lieu':
            return 0.0

        company_id = rec.employee_id.company_id.id
        company_name = rec.employee_id.company_id.name

        # Check if it's a public holiday
        if self._is_public_holiday(rec.check_in, company_id):
            return 0.0

        # Check against AbsentStart rule
        absent_rule = self.env['absent.start'].search([('company', '=', company_id)], limit=1)
        if absent_rule:
            absent_time = '{0:02.0f}:{1:02.0f}'.format(*divmod(absent_rule.time * 60, 60))
            absent_start_time = datetime.strptime(absent_time, "%H:%M").time()
            check_in_time = rec.check_in.time()
            if check_in_time > absent_start_time:
                # For device attendances, we still calculate late_check_in even if it's after absent time
                # but we don't change emp_status here
                pass

        week_day = rec.check_in.weekday()
        employee = rec.employee_id

        if employee.contract_id:
            # Check if it's a custom work day
            if getattr(employee.contract_id, rec.check_in.strftime('%A').lower(), False):
                return 0.0

            work_schedule = employee.contract_id.resource_calendar_id
            morning_schedules = work_schedule.attendance_ids.filtered(
                lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
            )

            for schedule in morning_schedules:
                work_from = schedule.hour_from
                work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
                check_in_time = rec.check_in.time()
                start_time = datetime.strptime(work_from_str, "%H:%M").time()

                # Check if company is Bay Emporium Ltd.-Factory Unit (Worker)
                if company_name == "Bay Emporium Ltd.-Factory Unit (Worker)":
                    # No grace period for this company - late from exact start time
                    if check_in_time > start_time:
                        late_duration = (datetime.combine(datetime.today(), check_in_time) -
                                         datetime.combine(datetime.today(), start_time))
                        late_check_in = late_duration.total_seconds() / 60
                    else:
                        late_check_in = 0.0
                else:
                    # Calculate grace period end (start_time + 15 minutes)
                    grace_end = (datetime.combine(datetime.today(), start_time) +
                                 timedelta(minutes=15)).time()
                    # Only calculate late minutes if check-in is after grace period
                    if check_in_time > grace_end:
                        late_duration = (datetime.combine(datetime.today(), check_in_time) -
                                         datetime.combine(datetime.today(), grace_end))
                        late_check_in = late_duration.total_seconds() / 60
                    else:
                        late_check_in = 0.0
        return late_check_in

    def _is_public_holiday(self, check_in_date, company_id):
        """
        Check if the given check_in_date is a public holiday for the company.
        """
        return self.env['resource.calendar.leaves'].search_count([
            ('leave_type', 'in', ['public', 'executive']),
            ('company_id', '=', company_id),
            ('resource_id', '=', False),
            ('date_from', '<=', check_in_date),
            ('date_to', '>=', check_in_date)
        ]) > 0