from odoo import models, fields, api, _, exceptions
from odoo.exceptions import ValidationError
from datetime import datetime
import calendar


class ForeignSalaryBIDA(models.Model):
    _name = 'foreign.salary.bida'
    _description = "BIDA Portion salary"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee")
    designation = fields.Char(string="Designation", compute='_compute_designation')
    department = fields.Many2one('hr.department', string="Department", compute='_compute_department', store=True)
    join_date = fields.Date(string="Join Date", tracking=True)
    payable_days = fields.Integer(string="Payable Days", tracking=True)
    basic_salary = fields.Float(string="Basic $", tracking=True)
    house_rent = fields.Float(string="House Rent $", tracking=True)
    medical = fields.Float(string="Medical $", tracking=True)
    conveyance = fields.Float(string="Conveyance $", tracking=True)
    allowance = fields.Float(string="Allowance $", tracking=True)
    gross_salary = fields.Float(string="Gross $", tracking=True)
    attendance_salary = fields.Float(string="Attendance Salary", compute='_compute_attendance_salary', tracking=True)
    salary_pay = fields.Float(string="Salary Pay $", compute='_compute_salary_pay', tracking=True,)
    advance = fields.Float(string="Advance", tracking=True)
    tds = fields.Float(string="TDS $", tracking=True)
    total_deduction = fields.Float(string="Total Deduction $", compute='_compute_total_deduction', tracking=True)
    net_pay = fields.Float(string="Net Pay $", store=True, compute='_compute_net_pay', tracking=True)
    salary_month = fields.Date(string="Salary Month", tracking=True)
    company = fields.Many2one('res.company', string="Company", tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirm', 'Confirm'), ('hr', 'HR Approved'), ('accounce', 'Accounts Approved'),
         ('finance', 'Finance'),
         ('m_approved', 'Management Approved')], string="Status", tracking=True)
    # New fields to store approval timestamps
    confirm_date = fields.Datetime(string="Confirmed Date", tracking=True)
    hr_approved_date = fields.Datetime(string="HR Approved Date", tracking=True)
    accounts_approved_date = fields.Datetime(string="Accounts Approved Date", tracking=True)
    finance_approved_date = fields.Datetime(string="Finance Approved Date", tracking=True)
    management_approved_date = fields.Datetime(string="Management Approved Date", tracking=True)
    held_up_approved_date = fields.Date(string="Held-up-Approved Date")
    remarks = fields.Char(string="Remarks", tracking=True)
    salary_held_up = fields.Selection(
        [('approved', 'Approved'), ('held-up', 'Help-Up'), ('held-up-approved', 'Help-Up-Approved')],
        default='approved',
        string="Salary", tracking=True)

    @api.onchange('employee')
    def _onchange_employee(self):
        if self.employee:
            # Fetch the corresponding data from foreign.salary.config
            foreign_salary = self.env['foreign.salary.config'].search(
                [('employee', '=', self.employee.id)], limit=1)
            if foreign_salary:
                self.basic_salary = foreign_salary.basic
                self.house_rent = foreign_salary.house_rent
                self.medical = foreign_salary.medical
                self.conveyance = foreign_salary.convence
                self.gross_salary = foreign_salary.gross
                self.tds = foreign_salary.tds
            # Fetch the join date from hr.employee model
            self.join_date = self.employee.initial_employment_date

    @api.depends('employee')
    def _compute_department(self):
        for record in self:
            if record.employee:
                record.department = record.employee.department_id.id
            else:
                record.department = False

    @api.depends('employee')
    def _compute_designation(self):
        for record in self:
            if record.employee and record.employee.job_id:
                record.designation = record.employee.job_id.name
            else:
                record.designation = False

    @api.depends('basic_salary', 'salary_month', 'payable_days')
    def _compute_attendance_salary(self):
        for record in self:
            if record.salary_month:
                month_days = self._get_days_in_month(record.salary_month)
                if month_days > 0:
                    # Calculate per-day salary only if month_days is valid (greater than 0)
                    per_day_salary = record.gross_salary / month_days if record.gross_salary else 0.0
                    record.attendance_salary = per_day_salary * record.payable_days
                else:
                    # If month_days is 0, set attendance_salary to 0 or handle appropriately
                    record.attendance_salary = 0.0
            else:
                record.attendance_salary = 0.0  # If salary_month is not set, set attendance salary to 0

    def _get_days_in_month(self, salary_month):
        """ Get the number of days in the month of a given date """
        if salary_month:
            # Extract year and month from the salary_month field
            year = salary_month.year
            month = salary_month.month
            # Use the calendar module to get the number of days in the month
            return calendar.monthrange(year, month)[1]
        return 0  # Return 0 if salary_month is not provided

    @api.depends('gross_salary')
    def _compute_salary_pay(self):
        for record in self:
            month_days = self._get_days_in_month(record.salary_month)
            # Calculate per-day salary
            per_day_salary = record.gross_salary / month_days if record.gross_salary else 0.0
            record.salary_pay = per_day_salary * record.payable_days

    @api.depends('advance', 'tds')
    def _compute_total_deduction(self):
        for record in self:
            record.total_deduction = record.advance + record.tds

    @api.depends('salary_pay', 'total_deduction')
    def _compute_net_pay(self):
        for record in self:
            record.net_pay = record.salary_pay - record.total_deduction

    def action_confirm_salary(self):
        if not self.env.user.has_group('approval_module.salary_access_prepared_level'):
            raise ValidationError('You do not have the necessary permissions to confirm salary.')
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'confirm' or record.state == 'm_approved' or record.state == 'accounce' or record.state == 'hr':
                raise exceptions.UserError(_("This record is already approved!"))
            record.write({'state': 'confirm', 'confirm_date': datetime.now()})

    def action_hr_approval_salary(self):
        if not self.env.user.has_group('approval_module.salary_access_hr_level'):
            raise ValidationError('You do not have the necessary permissions to Approve salary.')
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'hr' or record.state == 'm_approved' or record.state == 'accounce':
                raise exceptions.UserError(_("This record is already approved!"))
            record.write({'state': 'hr', 'hr_approved_date': datetime.now()})

    def action_accounce_approval_salary(self):
        if not self.env.user.has_group('approval_module.salary_access_accounce_level'):
            raise ValidationError('You do not have the necessary permissions to Approve salary.')
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'accounce' or record.state == 'm_approved':
                raise exceptions.UserError(_("This record is already approved!"))
            record.write({'state': 'accounce', 'accounts_approved_date': datetime.now()})

    def action_finance_approval_salary(self):
        if not self.env.user.has_group('approval_module.salary_access_accounce_level'):
            raise ValidationError('You do not have the necessary permissions to Approve salary.')
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'finance' or record.state == 'm_approved':
                raise exceptions.UserError(_("This record is already approved!"))
            record.write({'state': 'finance', 'finance_approved_date': datetime.now()})

    @api.model
    def action_managemenr_approval_salary(self):
        if not self.env.user.has_group('approval_module.salary_access_management_level'):
            raise ValidationError('You do not have the necessary permissions to Approve salary.')
        selected_records = self.env.context.get('active_ids', [])
        warning_message = None
        for record in self.browse(selected_records):
            if record.state == 'm_approved':
                raise exceptions.UserError(_("This record is already approved!"))
            record.write({'state': 'm_approved', 'management_approved_date': datetime.now()})

    def reverse_approval_salary(self):
        if not self.env.user.has_group('approval_module.salary_access_super_level'):
            raise ValidationError('You do not have the necessary permissions to Approve salary.')
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'm_approved':
                record.write({'state': 'finance'})

    def action_approve_held_up(self):
        if not self.env.user.has_group('approval_module.salary_access_super_level'):
            raise ValidationError('You do not have the necessary permissions to Approve held-up salary.')
        for record in self:
            if record.salary_held_up == 'held-up':
                record.write({
                    'salary_held_up': 'held-up-approved',
                    'held_up_approved_date': fields.Datetime.now()
                })