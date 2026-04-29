from odoo import models, fields, api, _, exceptions
from odoo.exceptions import ValidationError
from datetime import datetime



class FactoryHrFestivalBonus(models.Model):
    _name = 'hr.factory.festival.bonus'
    _description = 'Factory Employee Festival Bonus'
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string='Employee',required=True)
    employee_serial = fields.Char(string='Employee Serial', required=True)
    designation = fields.Char(string='Designation')
    department = fields.Char(string='Department')
    joining_date = fields.Date(string='Joining Date')
    festival_date = fields.Date(string='Festival Date')
    total_days = fields.Integer(string='Total Days')
    service_length_year = fields.Integer(string='Service Length in Years')
    service_length_month = fields.Integer(string='Service Length in Months')
    service_length_day = fields.Integer(string='Service Length in Days')
    gross_salary = fields.Float(string='Gross Salary')
    festival_bonus = fields.Integer(string='Festival Bonus')
    remarks = fields.Text(string='Remarks')
    salary_month = fields.Date(string="Salary Month", tracking=True)
    company = fields.Many2one('res.company', string="Company", tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirm', 'Confirm'), ('hr', 'HR Approved'), ('accounce', 'Accounts Approved'),
         ('finance', 'Finance'),
         ('m_approved', 'Management Approved')], default='draft', string="Status", tracking=True)
    # New fields to store approval timestamps
    confirm_date = fields.Datetime(string="Confirmed Date", tracking=True)
    hr_approved_date = fields.Datetime(string="HR Approved Date", tracking=True)
    accounts_approved_date = fields.Datetime(string="Accounts Approved Date", tracking=True)
    finance_approved_date = fields.Datetime(string="Finance Approved Date", tracking=True)
    management_approved_date = fields.Datetime(string="Management Approved Date", tracking=True)
    held_up_approved_date = fields.Date(string="Held-up-Approved Date")
    salary_held_up = fields.Selection(
        [('approved', 'Approved'), ('held-up', 'Help-Up'), ('held-up-approved', 'Help-Up-Approved')],
        default='approved',
        string="Bonus", tracking=True)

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