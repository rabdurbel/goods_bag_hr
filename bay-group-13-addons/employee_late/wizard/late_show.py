import math

from odoo import api, fields, models, _
from datetime import date, datetime, time
from datetime import timedelta
from odoo.exceptions import ValidationError


class LateShow(models.TransientModel):
    _name = 'late.show'
    _description = "late.show model for late show of an employee"

    employee = fields.Many2one('hr.employee', string="Employee", required=True)
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    month_name = fields.Char("Month Name")
    total_late = fields.Integer(string="Total Late")
    total_present = fields.Integer(string="Total Present")
    num_of_day = fields.Integer(string="Number Of days")

    # employee wise late show
    @api.onchange('employee')
    def onchange_attendance_count(self):
        if self.employee:
            # formated date
            fmt = '%Y-%m-%d'
            date_from = datetime.strptime(str(self.date_from), fmt)
            date_to = datetime.strptime(str(self.date_to), fmt)
            day_count = date_to - date_from
            # between these two date calculate number of days
            day_counts = 1 + day_count.days
            self.num_of_day = day_counts
            print("total days from date_from to date_to", day_counts)
            # between these two date calculate number of month name
            month_list = [datetime.strptime('%2.2d-%2.2d' % (year, month), '%Y-%m').strftime('%b-%Y')
                          for year in range(date_from.year, date_to.year + 1)
                          for month in range(date_from.month if year == date_to.year else 1,
                                             date_to.month + 1 if year == date_to.year else 13)]
            self.month_name = month_list
            # calculate attendance and late of an employee
            attendance = self.env['hr.attendance'].search(
                [('employee_id', '=', self.employee.id), ('check_in', '>=', self.date_from),
                 ('check_in', '<=', self.date_to)])
            print("attendance===", attendance)
            print("total attendance between these date ranges===", len(attendance))
            self.total_present = len(attendance)
            late = 0
            for rec in attendance:
                if rec.late_check_in > 0 and rec.late_approve == False:
                    # late += 1
                    self.total_late += 1
            print("total late between these date ranges", late)


