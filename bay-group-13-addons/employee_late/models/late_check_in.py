from odoo import models, fields, api, _
from datetime import datetime, timedelta, date
from pytz import timezone, UTC, utc
import pytz
from odoo.exceptions import ValidationError


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    custom_check_in = fields.Datetime(string="Check-In", compute="_compute_modified_times", store=True)
    custom_check_out = fields.Datetime(string="Check-Out", compute="_compute_modified_times", store=True)
    late_check_in = fields.Integer(string="Late Check-in(Minutes)", compute="get_late_minutes", store=True)
    late_comment = fields.Char(string="Late Reason")
    late_approve = fields.Boolean(default=False, string="Late Approve")
    late_adjusted = fields.Boolean(default=False, string="Late Adjusted")
    lieu_adjust = fields.Selection([('half', 'Half'), ('full', 'Full')], string="Lieu Status")
    lieu_adjusted = fields.Boolean(default=False, string="Lieu Adjusted")
    emp_status = fields.Selection([('travel', 'Travel'), ('lieu', 'Lieu'), ('overtime', 'Overtime')], string="Status")
    comment = fields.Char(string="Comment")
    ot_hour = fields.Float(string="OT")

    @api.depends('check_in', 'check_out', 'custom_check_in', 'custom_check_out')
    def _compute_modified_times(self):
        for attendance in self:
            if attendance.custom_check_in:
                attendance.check_in = attendance.custom_check_in + timedelta(hours=6)
            if attendance.custom_check_out:
                attendance.check_out = attendance.custom_check_out + timedelta(hours=6)

            if attendance.check_in:
                attendance.custom_check_in = attendance.check_in - timedelta(hours=6)
            else:
                attendance.custom_check_in = False
            if attendance.check_out:
                attendance.custom_check_out = attendance.check_out - timedelta(hours=6)
            else:
                attendance.custom_check_out = False

    # if day is holiday then it is applicable for lieu or overtime if general day then not eligible for lieu
    # @api.depends('check_in', 'emp_status')
    # def onchange_day_check_for_lieu(self):
    #     for rec in self:
    #         if rec.employee_id.contract_id.friday and rec.check_in.strftime("%A") == 'Friday':
    #             rec.emp_status = 'lieu'
    #         elif rec.employee_id.contract_id.saturday and rec.check_in.strftime("%A") == 'Saturday':
    #             rec.emp_status = 'lieu'
    #         elif (rec.employee_id.contract_id.friday and rec.check_in.strftime("%A") != 'Friday') or (rec.employee_id.contract_id.saturday and rec.check_in.strftime("%A") != 'Saturday'):
    #             if rec.emp_status == 'lieu':
    #                 raise ValidationError(_("You can take lieu only your holiday !!!, This is your general day duty man!!!!"))

    @api.depends('check_in', 'emp_status')
    def get_late_minutes(self):
        for rec in self:
            rec.late_check_in = 0.0
            if rec.check_in and rec.emp_status != 'lieu':
                week_day = rec.check_in.weekday()  # Get the weekday of custom_check_in
                employee = rec.employee_id
                if employee.contract_id:
                    work_schedule = employee.contract_id.resource_calendar_id
                    for schedule in work_schedule.attendance_ids.filtered(
                            lambda x: x.dayofweek == str(week_day) and x.day_period == 'morning'):
                        work_from = schedule.hour_from
                        work_from_str = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
                        custom_check_in_time = rec.check_in.time()
                        start_time = datetime.strptime(work_from_str, "%H:%M").time()
                        t1 = timedelta(hours=custom_check_in_time.hour, minutes=custom_check_in_time.minute)
                        t2 = timedelta(hours=start_time.hour, minutes=start_time.minute)
                        if custom_check_in_time > start_time:
                            late_duration = t1 - t2
                            rec.late_check_in = late_duration.total_seconds() / 60
                        if rec.emp_status == 'lieu':
                            rec.late_check_in = 0


    # @api.depends('custom_check_in')
    # def get_late_minutes(self):
    #     for rec in self:
    #         rec.late_check_in = 0.0
    #         if rec.custom_check_in:
    #             week_day = rec.sudo().check_in.weekday()
    #             print('week_day', week_day)
    #             if rec.employee_id.contract_id:
    #                 work_schedule = rec.sudo().employee_id.contract_id.resource_calendar_id
    #                 for schedule in work_schedule.sudo().attendance_ids:
    #                     if schedule.dayofweek == str(week_day) and schedule.day_period == 'morning':
    #                         work_from = schedule.hour_from
    #                         result = '{0:02.0f}:{1:02.0f}'.format(*divmod(work_from * 60, 60))
    #                         print("result :", result)
    #                         user_tz = self.env.user.tz
    #                         dt = rec.custom_check_in
    #
    #                         if user_tz in pytz.all_timezones:
    #                             old_tz = pytz.timezone('UTC')
    #                             new_tz = pytz.timezone('Asia/Dhaka')  # Use Asia/Dhaka time zone
    #                             dt = pytz.UTC.localize(dt).astimezone(new_tz).replace(tzinfo=None)
    #                         str_time = dt.strftime("%H:%M")
    #                         check_in_date = datetime.strptime(str_time, "%H:%M").time()
    #                         start_date = datetime.strptime(result, "%H:%M").time()
    #                         t1 = timedelta(hours=check_in_date.hour, minutes=check_in_date.minute)
    #                         t2 = timedelta(hours=start_date.hour, minutes=start_date.minute)
    #                         if check_in_date > start_date:
    #                             final = t1 - t2
    #                             print("final", final)
    #                             rec.late_check_in = final.total_seconds() / 60


