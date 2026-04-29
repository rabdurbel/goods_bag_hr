# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from datetime import timedelta, datetime
from pytz import timezone
from odoo.exceptions import ValidationError


class BayHrEmployeeTravelling(models.Model):
    _name = 'bay_hr_employee_travelling'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Bay Employee Travelling'
    _rec_name = "employee_id"

    def get_company_ids(self):
        company_ids = self.env.companies
        return [('id', 'in', company_ids.ids)]


    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    designation_id = fields.Many2one('hr.job',
                                     related="employee_id.job_id",
                                     string="Designation", store=True)
    department_id = fields.Many2one('hr.department',
                                    related="employee_id.department_id",
                                    string="Department", store=True)
    company_id = fields.Many2one('res.company', required=True,
                                 # related="employee_id.company_id",
                                 default=lambda self: self.env.company,
                                 domain=get_company_ids,
                                 string="Company", store=True)
    date = fields.Date(string='Submit Date', index=True, copy=False, required=True)
    employee_travelling_line_ids = fields.One2many('bay_hr_employee_travelling_line', 'travel_id',
                                                   string='Travel Program', copy=True)

    # state = fields.Selection([
    #     ('draft', 'Draft'),
    #     ('confirm', 'Confirm'),
    #     ('approve', 'Department'),
    #     ('done', 'HR'),
    #     ('unit', 'Unit'),
    #     ('management', 'Management'),
    #     ('validated', 'Validated'),
    #     ('cancel', 'Cancel')
    # ], readOnly=True, required=True, tracking=True, default='draft', help="State of this Travelling Program")

    state = fields.Selection([
        ('draft', 'To Submit'),
        ('confirm', 'To Approve'),
        ('validate1', 'Department'),
        ('hr', 'HR'),
        ('unit', 'Unit'),
        ('management', 'Management'),
        ('validate', 'Validated'),
        ('refuse', 'Refused'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, tracking=True, default='draft')

    def approve_travel_state(self):
        for rec in self:
            # Check if there is any approver line assigned to the employee
            if not rec.employee_id.approver_line_ids:
                raise ValidationError("No approver assigned to the employee.")
            # Find the appropriate approver line where employee_approver matches the current user's employee_id
            user = self.env.user
            emp_id = self.env['hr.employee'].search([('user_id', '=', user.id)])
            # user_employee_id = self.env.user.employee_id.id
            matching_approver_line = rec.employee_id.approver_line_ids.filtered(lambda line: line.employee_approver.id == emp_id.id)
            print("matching_approver_line ", matching_approver_line)
            # Check if there is a matching approver line
            if matching_approver_line:
                # Check if the matching approver line's state is one of the valid states
                valid_states = ['validate1', 'hr', 'unit', 'management', 'validate', 'refuse']
                if matching_approver_line.state in valid_states:
                    # Update the state of the leave request
                    rec.state = matching_approver_line.state
                    if rec.state == 'validate':
                        rec.attendance_generate_from_movement()
                    return True  # Exit the loop and method if state is updated successfully
                else:
                    raise ValidationError("You are not authorized to approve this Travel request.")
            else:
                raise ValidationError("You are not assigned as an approver for this Travel request.")

    def button_confirm(self):
        self.write({
            'state': 'confirm',
        })

    def button_cancel(self):
        self.write({
            'state': 'cancel',
        })

    def button_draft(self):
        self.write({
            'state': 'draft',
        })

    # this function is for generate attendance from travelling form. who are travelling so they can't give attendance
    # that's why we need to generate attendance
    def attendance_generate_from_movement(self):
        attendance_obj = self.env['hr.attendance']
        message = ''
        for travel in self:
            for travel_line in travel.employee_travelling_line_ids:
                employee_id = travel.employee_id
                travel_date = travel_line.travel_date
                print("travel_date ", travel_date)
                travel_time = travel_line.travel_time
                travel_time_to = travel_line.travel_time_to
                # Create datetime objects for check_in and check_out
                check_in_datetime = datetime(
                    year=travel_date.year,
                    month=travel_date.month,
                    day=travel_date.day,
                    # hour=int(travel_time) - 6,
                    hour=int(travel_time),
                    minute=int((travel_time - int(travel_time)) * 60),
                    second=0,
                )
                print("Travel time", check_in_datetime)
                check_out_datetime = datetime(
                    year=travel_date.year,
                    month=travel_date.month,
                    day=travel_date.day,
                    # hour=int(travel_time_to) - 6,
                    hour=int(travel_time_to),
                    minute=int((travel_time_to - int(travel_time_to)) * 60),
                    second=0,
                )
                # Check if attendance record already exists for the employee and date
                existing_attendance = attendance_obj.search([
                    ('employee_id', '=', employee_id.id),
                    ('check_in', '>=', travel_date),
                    ('check_in', '<=', travel_date),
                ], limit=1)
                print("existing_attendance", existing_attendance)
                if existing_attendance:
                    # if employee travelling or do duty in holiday then it will make lieu
                    if employee_id.contract_id and employee_id.contract_id.friday and travel_date.weekday() == 4:
                        emp_status = "lieu"
                        comment = "Movement"
                    elif employee_id.contract_id and employee_id.contract_id.saturday and travel_date.weekday() == 5:
                        emp_status = "lieu"
                        comment = "Movement"
                    else:
                        emp_status = "travel"
                        comment = "Movement"
                    # Update check_out if check_in exists, else update check_in
                    if existing_attendance.check_in:
                        print("existing_attendance", existing_attendance.check_in)
                        if existing_attendance.check_in > check_in_datetime:
                            existing_attendance.write({'check_in': check_in_datetime, 'custom_check_in': check_in_datetime - timedelta(hours=6), 'emp_status': emp_status, 'comment': comment})
                        if existing_attendance.check_out > check_out_datetime:
                            check_out_datetime = existing_attendance.check_out
                        existing_attendance.write({'check_out': check_out_datetime, 'custom_check_out': check_out_datetime - timedelta(hours=6), 'emp_status': emp_status, 'comment': comment})
                        message = _('Attendance record updated.')
                    else:
                        existing_attendance.write({'check_in': check_in_datetime})
                        message = _('Attendance record updated.')
                else:
                    # Create a new attendance record
                    print("ok", check_in_datetime.strftime('%Y-%m-%d %H:%M:%S'))
                    # if employee travelling or do duty in holiday then it will make lieu
                    if employee_id.contract_id and employee_id.contract_id.friday and travel_date.weekday() == 4:
                        emp_status = "lieu"
                        comment = "Movement"
                    elif employee_id.contract_id and employee_id.contract_id.saturday and travel_date.weekday() == 5:
                        emp_status = "lieu"
                        comment = "Movement"
                    else:
                        emp_status = "travel"
                        comment = "Movement"
                    attendance_obj.create({
                        'employee_id': employee_id.id,
                        'check_in': check_in_datetime,
                        'check_out': check_out_datetime,
                        'emp_status': emp_status,
                        'comment': comment
                    })
                    message = _('New attendance record created.')
        current_user = self.env.user
        if message:
            # Show a web notification with the message if it's not empty
            self.env['bus.bus'].sendone(
                (self._cr.dbname, 'res.partner', current_user.partner_id.id),
                {'type': 'simple_notification', 'title': _('Success'), 'message': message}
            )
        return True


class BayHrEmployeeTravellingLine(models.Model):
    _name = 'bay_hr_employee_travelling_line'
    _description = 'bay_hr_employee_travelling_line'

    travel_id = fields.Many2one('bay_hr_employee_travelling', 'Travelling Program', ondelete="cascade")

    travel_date = fields.Date(string='Travel Date', index=True, required=True, copy=False)
    travel_time = fields.Float(string="Time From", index=True, copy=False, required=True,)
    travel_time_to = fields.Float(string="Time To", index=True, copy=False, required=True,)
    location_from = fields.Char(string="From", required=True, size=250, help="From can be maximum 250 characters")
    location_to = fields.Char(string="To", required=True, size=250, help="To can be maximum 250 characters")
    purpose_of_visit = fields.Text(string="Purpose of Visit")

    travelling_expense_ids = fields.One2many('bay_hr_employee_travelling_expense', 'travel_line_id',
                                             string='Travel Expenses', copy=True)


class BayHrEmployeeTravellingExpense(models.Model):
    _name = 'bay_hr_employee_travelling_expense'
    _description = 'bay_hr_employee_travelling_expense'

    travel_line_id = fields.Many2one('bay_hr_employee_travelling_line', 'Travelling Program', ondelete="cascade")

    travel_expense_date = fields.Date(string='Expense Date', required=True, index=True, copy=False)
    location_from = fields.Char(string="From", required=True, size=250, help="From can be maximum 250 characters")
    location_to = fields.Char(string="To", required=True, size=250, help="To can be maximum 250 characters")

    transport_mode = fields.Char(string="Transport Mode", size=100,
                                 help="Transport mode can be maximum 100 characters")
    transport_cost = fields.Float(string="Transport Cost")

    lodge = fields.Float(string="Lodge")
    daily_allowance = fields.Float(string="Daily Allowance")
    refreshment = fields.Float(string="Refreshment")
    other_entertainment = fields.Float(string="Other")

    total = fields.Float(string="Total Amount", store=True)

    @api.onchange("transport_cost", "lodge", "daily_allowance", "refreshment", "other_entertainment")
    def _onchange_calc_total(self):
        if self.transport_cost or self.lodge or self.daily_allowance or self.refreshment or self.other_entertainment:
            self.total = (self.transport_cost +
                          self.lodge + self.daily_allowance +
                          self.refreshment + self.other_entertainment)
