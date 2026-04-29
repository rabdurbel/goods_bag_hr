from odoo import fields, models, api, _, exceptions
from datetime import datetime
from odoo.exceptions import ValidationError


class SalaryDetails(models.Model):
    _name = 'salary.details'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Employee Salary Details"
    # _order = 'sequence desc'

    employee = fields.Many2one('hr.employee', string="Employee")
    designation = fields.Char(string="Designation")
    department = fields.Many2one('hr.department', string="Department", compute='_compute_department', store=True)
    join_date = fields.Date(string="Join Date", tracking=True)
    payable_days = fields.Integer(string="Payable Days", tracking=True)
    basic_salary = fields.Float(string="Basic", tracking=True)
    house_rent = fields.Float(string="House Rent", tracking=True)
    medical = fields.Float(string="Medical", tracking=True)
    transport = fields.Float(string="Transport", tracking=True)
    gross_salary = fields.Float(string="Gross", tracking=True)
    absent_late_deduct = fields.Float(string="Absent/Late", tracking=True)
    attendance_salary = fields.Float(string="Attendance Salary", tracking=True)
    increment_arrear = fields.Float(string="Inc Arrear", tracking=True)
    ot = fields.Float(string="Arrear/Others", tracking=True)
    allowance = fields.Float(string="Allowance", tracking=True)
    salary_pay = fields.Float(string="Salary Pay", tracking=True)
    advance = fields.Float(string="Advance", tracking=True)
    tds = fields.Float(string="TDS", tracking=True)
    lunch_contribution = fields.Float(string="Lunch Cont", tracking=True)
    total_deduction = fields.Float(string="Total Deduction", tracking=True)
    consolidated = fields.Float(string="Net Payable", tracking=True)
    net_pay_without_increment = fields.Float(string="Net Pay Without Inc", compute='_compute_net_pay_without_increment', store=True, tracking=True)
    salary_month = fields.Date(string="Salary Month", tracking=True)
    company = fields.Many2one('res.company', string="Company", tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirm', 'Confirm'), ('hr', 'HR Approved'), ('accounce', 'Accounts Approved'), ('finance', 'Finance'),
         ('m_approved', 'Management Approved')], string="Status", tracking=True)
    # New fields to store approval timestamps
    confirm_date = fields.Datetime(string="Confirmed Date", tracking=True)
    hr_approved_date = fields.Datetime(string="HR Approved Date", tracking=True)
    accounts_approved_date = fields.Datetime(string="Accounts Approved Date", tracking=True)
    finance_approved_date = fields.Datetime(string="Finance Approved Date", tracking=True)
    management_approved_date = fields.Datetime(string="Management Approved Date", tracking=True)
    held_up_approved_date = fields.Date(string="Held-up-Approved Date")
    remarks = fields.Char(string="Remarks", tracking=True)
    salary_held_up = fields.Selection([('approved', 'Approved'), ('held-up', 'Help-Up'), ('held-up-approved', 'Help-Up-Approved')], default='approved',
                                      string="Salary", tracking=True)
    # sequence = fields.Integer(string='Sequence', compute='update_sequence', store=True)
    # is_even_line = fields.Boolean(string='Is Even?', compute='_compute_is_even_line', store=True)

    # def update_sequence(self):
    #     for index, rec in enumerate(self.search([]), start=1):
    #         rec.sequence = index
    #
    # @api.depends('sequence')
    # def _compute_is_even_line(self):
    #     for rec in self:
    #         rec.is_even_line = (rec.sequence % 2) == 0

    @api.depends('consolidated', 'increment_arrear')
    def _compute_net_pay_without_increment(self):
        for record in self:
            record.net_pay_without_increment = record.consolidated - record.increment_arrear

    @api.depends('employee')
    def _compute_department(self):
        for record in self:
            if record.employee:
                record.department = record.employee.department_id.id
            else:
                record.department = False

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