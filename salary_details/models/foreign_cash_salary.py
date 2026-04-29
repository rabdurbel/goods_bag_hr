from odoo import models, fields, api, _, exceptions
from odoo.exceptions import ValidationError
from datetime import datetime

class ForeignCashSalary(models.Model):
    _name = 'foreign.cash.salary'
    _description = "Foreign Cash Salary"
    _rec_name = 'employee'

    employee = fields.Many2one('hr.employee', string="Employee")
    currency = fields.Selection([('usd', 'USD'), ('inr', 'INR'), ('bdt', 'BDT')], string="Currency")
    currency_rate = fields.Float(string="Rate")
    salary_by_currency = fields.Float(string="Salary By Currency")
    gross_salary = fields.Integer(string="Gross Salary", compute="compute_salary", store=True)
    paid_bida = fields.Float(string="Paid BIDA Portion")
    emp_tds = fields.Float(string="EMP TDS")
    company_tds = fields.Float(string="Company TDS")
    remittance_amount = fields.Float(string="Remittance Amount")
    remittance_emp = fields.Float(string="Remittance EMP")
    remittance_company = fields.Float(string="Remittance Company")
    refundable_to_company = fields.Float(string="Refundable To Company")
    arrear = fields.Float(string="Arrear")
    advance = fields.Float(string="Advance")
    net_payable_cash = fields.Float(string="Net Payable Cash", compute='compute_payable', store=True)
    company = fields.Many2one('res.company', string="Company", tracking=True)
    salary_month = fields.Date(string="Salary Month", tracking=True)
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

    @api.depends('currency_rate', 'salary_by_currency')
    def compute_salary(self):
        for rec in self:
            rec.gross_salary = round(rec.salary_by_currency / rec.currency_rate)


    @api.onchange('employee')
    def _onchange_employee(self):
        if self.employee:
            # Fetch the corresponding data from foreign.salary.config
            foreign_salary = self.env['foreign.salary.bida'].search(
                [('employee', '=', self.employee.id)], limit=1)
            if foreign_salary:
                # self.gross_salary = foreign_salary.gross_salary
                self.paid_bida = foreign_salary.net_pay

    @api.depends('gross_salary', 'emp_tds', 'company_tds', 'remittance_amount', 'refundable_to_company', 'arrear', 'advance')
    def compute_payable(self):
        for rec in self:
            rec.net_payable_cash = rec.gross_salary - rec.emp_tds - rec.company_tds - rec.remittance_amount + rec.arrear - rec.advance - rec.refundable_to_company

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