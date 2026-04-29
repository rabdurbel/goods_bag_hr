from odoo import api, fields, models, _
from datetime import date, datetime, time
from datetime import timedelta
from odoo.exceptions import ValidationError


class AttendanceCount(models.Model):
    _inherit = 'hr.payslip'
    _description = 'Employee attendance count'

    @api.onchange('employee_id')
    def onchange_attendance_count(self):
        fmt = '%Y-%m-%d'
        d1 = datetime.strptime(str(self.date_from), fmt)
        d2 = datetime.strptime(str(self.date_to), fmt)
        day_count = d2 - d1
        day_counts = 1 + day_count.days
        print("total days from date_from to date_to", day_counts)
        month_list = [datetime.strptime('%2.2d-%2.2d' % (year, month), '%Y-%m').strftime('%b-%Y')
                      for year in range(d1.year, d2.year + 1)
                      for month in range(d1.month if year == d2.year else 1,
                                         d2.month + 1 if year == d2.year else 13)]
        print("month_list", month_list)
        if self.employee_id:
            attendance = self.env['hr.attendance'].search(
                [('employee_id', '=', self.employee_id.id), ('check_in', '>=', self.date_from),
                 ('check_in', '<=', self.date_to)])
            print("attendance===", attendance)
            print("total attendance between these date ranges===", len(attendance))
            late = 0
            for rec in attendance:
                if rec.late_check_in > 0:
                    late += 1
            print("total late between these date ranges", late)
            # return attendance

    def calculate_weekend_days(self, employee_id, date_from, date_to):
        # Initialize the count of weekend days to 0.
        weekend_count = 0
        # Iterate through the dates in the date range.
        current_date = date_from
        while current_date <= date_to:
            # Check if the current day is Friday (4) or Saturday (5).
            if current_date.weekday() in [4, 5]:
                # Check if the employee has a contract and the corresponding field is True.
                if employee_id.contract_id and (current_date.weekday() == 4 and employee_id.contract_id.friday) or (
                        current_date.weekday() == 5 and employee_id.contract_id.saturday):
                    weekend_count += 1
            # Move to the next day.
            current_date += timedelta(days=1)
        return weekend_count

    @api.onchange("employee_id")
    def onchange_employee(self):
        # date formate
        fmt = '%Y-%m-%d'
        date_from = datetime.strptime(str(self.date_from), fmt)
        date_to = datetime.strptime(str(self.date_to), fmt)
        day_count = date_to - date_from
        # total day of between two ranges
        day_counts = 1 + day_count.days
        print("total days from date_from to date_to", day_counts)
        # total weekend
        weekends = self.calculate_weekend_days(self.employee_id, self.date_from, self.date_to)
        # if employee select then all logic will work
        if self.contract_id:
            attendances = self.env['hr.attendance'].search(
                [('employee_id', '=', self.employee_id.id), ('emp_status', '!=', 'lieu'),
                 ('check_in', '>=', self.date_from),
                 ('check_in', '<=', self.date_to)])
            attendance_data = 0
            late = 0
            for rec in attendances:
                if rec.late_check_in == 0 or rec.late_approve == True or rec.late_adjusted == True:
                    attendance_data += 1
                if rec.late_check_in > 0 and rec.late_approve == False and rec.late_adjusted == False:
                    late += 1
            print("attendance data: ", attendance_data)
            print("late data: ", late)

            public_holiday = self.env['resource.calendar.leaves'].search(
                [('date_from', '>=', self.date_from), ('date_to', '<=', self.date_to), ('resource_id', '=', False)])

            leave_data = self.env['hr.leave'].search(
                [('employee_id', '=', self.employee_id.id), ('holiday_status_id', '!=', 'Lieu Leave'),
                 ('holiday_status_id', '!=', 'Short Leave'),
                 ('request_date_from', '>=', self.date_from),
                 ('request_date_to', '<=', self.date_to)])
            lieu_leave_data = self.env['hr.leave'].search(
                [('employee_id', '=', self.employee_id.id), ('holiday_status_id', '=', 'Lieu Leave'),
                 ('state', '=', 'validate'), ('request_date_from', '>=', self.date_from),
                 ('request_date_to', '<=', self.date_to)])
            print("lieu leave data: ", lieu_leave_data)
            self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                {
                    'name': "total days of this month",
                    'code': "month",
                    'number_of_days': day_counts,
                    'contract_id': self.contract_id,
                }
            )
            if late < 3 and len(attendances) > 5:
                self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                    {
                        'name': "work days of this month",
                        'code': "work30",
                        'number_of_days': len(attendances) + weekends + len(public_holiday),
                        'contract_id': self.contract_id,
                    }
                )
            else:
                raise ValidationError(
                    _("please Adjust late or he/she has not sufficient attendance for generate salary."))
                # self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                #     {
                #         'name': "work days of this month",
                #         'code': "work30",
                #         'number_of_days': attendance_data,
                #         'contract_id': self.contract_id,
                #     }
                # )
            approved_leave_days = 0
            approved_leave_hours = 0
            not_approved_leave_days = 0
            not_approved_leave_hours = 0
            for leave in leave_data:
                if leave.state == 'validate':
                    if leave.number_of_days > 0 and (leave.request_unit_hours == False):
                        approved_leave_days += leave.number_of_days
                    if (leave.number_of_hours_display > 0) and (leave.request_unit_hours == False):
                        approved_leave_hours += leave.number_of_hours_display
                    if (leave.leave_hours > 0) and (leave.request_unit_hours == True):
                        approved_leave_hours += leave.leave_hours
                else:
                    if leave.number_of_days > 0 and (leave.request_unit_hours == False):
                        not_approved_leave_days += leave.number_of_days
                    if (leave.number_of_hours_display > 0) and (leave.request_unit_hours == False):
                        not_approved_leave_hours += leave.number_of_hours_display
                    if (leave.leave_hours > 0) and (leave.request_unit_hours == True):
                        not_approved_leave_hours += leave.leave_hours
            approved_leave_days_decimal = approved_leave_hours / 9
            print("approved_leave_days_decimal", approved_leave_days)
            approved_leave_days_final = approved_leave_days_decimal + approved_leave_days
            self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                {
                    'name': 'total approved leave',
                    'code': "approve_leave",
                    'number_of_days': approved_leave_days_final,
                    'number_of_hours': approved_leave_hours,
                    'contract_id': self.contract_id,
                }
            )
            not_approved_leave_days_decimal = not_approved_leave_hours / 9
            print("not_approved_leave_days_decimal", not_approved_leave_days_decimal)
            not_approved_leave_days_final = not_approved_leave_days_decimal + not_approved_leave_days
            if not_approved_leave_days or not_approved_leave_hours > 0:
                self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                    {
                        'name': 'total rejection leave',
                        'code': "leave",
                        'number_of_days': not_approved_leave_days_final,
                        'number_of_hours': not_approved_leave_hours,
                        'contract_id': self.contract_id,
                    }
                )
            if len(lieu_leave_data) > 0:
                self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                    {
                        'name': 'total lieu leave',
                        'code': "lieu",
                        'number_of_days': len(lieu_leave_data),
                        'contract_id': self.contract_id,
                    }
                )
            paid_days = len(attendances) + weekends + len(public_holiday) + approved_leave_days_final + len(lieu_leave_data)
            absent_days = (day_counts - paid_days) + not_approved_leave_days_final
            if absent_days:
                self.worked_days_line_ids += self.env['hr.payslip.worked_days'].new(
                    {
                        'name': 'Absent',
                        'code': "absent",
                        'number_of_days': absent_days,
                        'contract_id': self.contract_id,
                    }
                )
