from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta


class LateSupport(models.TransientModel):
    _name = 'late.support'
    _description = "Late Support"

    start_date = fields.Date(string="Start Date", required=True)
    end_date = fields.Date(string="End Date", required=True)
    company_id = fields.Many2one('res.company', string="Company")

    def action_update_late_minutes(self):
        """
        Action method called from the wizard button to update late minutes
        """
        self.ensure_one()
        # Validate dates
        if self.start_date > self.end_date:
            raise UserError(_("End date must be greater than or equal to start date"))
        # Prepare domain for attendance search
        domain = [
            ('check_in', '>=', self.start_date),
            ('check_in', '<=', self.end_date.strftime('%Y-%m-%d') + ' 23:59:59')
        ]
        if self.company_id:
            domain.append(('employee_id.company_id', '=', self.company_id.id))
        # Get attendance records
        attendance_records = self.env['hr.attendance'].search(domain)
        if not attendance_records:
            raise UserError(_("No attendance records found for the selected criteria"))

        updated_count = 0
        # Process records in batches
        batch_size = 100
        for i in range(0, len(attendance_records), batch_size):
            batch = attendance_records[i:i + batch_size]
            for attendance in batch:
                # Reset late check-in
                late_minutes = 0.0

                if attendance.check_in and attendance.emp_status != 'lieu':
                    # Check public holiday
                    if not attendance._is_public_holiday(attendance.check_in, attendance.employee_id.company_id.id):
                        week_day = attendance.check_in.weekday()
                        employee = attendance.employee_id
                        company_name = employee.company_id.name
                        if employee.contract_id:
                            # Check if it's a rest day
                            if not getattr(employee.contract_id, attendance.check_in.strftime('%A').lower(), False):
                                # Get work schedule
                                work_schedule = employee.contract_id.resource_calendar_id
                                morning_schedules = work_schedule.attendance_ids.filtered(
                                    lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'
                                )

                                for schedule in morning_schedules:
                                    work_from = schedule.hour_from
                                    work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
                                    check_in_time = attendance.check_in.time()
                                    start_time = datetime.strptime(work_from_str, "%H:%M").time()

                                    # SPECIAL HANDLING FOR Bay Emporium Ltd.-Factory Unit (Worker)
                                    if company_name == "Bay Emporium Ltd.-Factory Unit (Worker)":
                                        # No grace period - late from exact start time
                                        if check_in_time > start_time:
                                            delta = datetime.combine(datetime.today(), check_in_time) - \
                                                    datetime.combine(datetime.today(), start_time)
                                            late_minutes = delta.total_seconds() / 60
                                    else:
                                        # Standard 15-minute grace period for other companies
                                        grace_end = (datetime.combine(datetime.today(), start_time) +
                                                     timedelta(minutes=15)).time()
                                        if check_in_time > grace_end:
                                            delta = datetime.combine(datetime.today(), check_in_time) - \
                                                    datetime.combine(datetime.today(), grace_end)
                                            late_minutes = delta.total_seconds() / 60

                # Write only if changed to minimize writes
                if attendance.late_check_in != late_minutes:
                    attendance.write({'late_check_in': late_minutes})
                    updated_count += 1
            self.env.cr.commit()  # Commit after each batch

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Success"),
                'message': _("Updated late minutes for %d attendance records between %s and %s") % (
                    updated_count,
                    self.start_date,
                    self.end_date
                ),
                'sticky': False,
                'type': 'success',
            }
        }