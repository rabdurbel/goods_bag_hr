from odoo import fields, models, api,_
from datetime import datetime, timedelta
from odoo.exceptions import UserError


class LoanRequest(models.Model):
    _name = 'loan.loan'
    _description = "loan request from employee"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee", default=lambda self: self.env.user.employee_id.id)
    # default = lambda self: self.env.user.employee_id.id  domain="[('user_id', '=', uid)]"
    loan_type = fields.Selection([('personal', 'Personal'), ('official', 'Official')], string="Loan Type")
    payment_type = fields.Selection([('payroll', 'Payroll'), ('cash', 'Cash')], string="Payment Type")
    loan_date = fields.Date(string="Loan Date")
    deduction_date = fields.Date(string="Deduction valid From")
    company = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company.id)
    # previous_due = fields.Boolean(string="Previous Due")
    loan_amount = fields.Float(string="Loan Amount")
    installment_amount = fields.Float(string="Installment Amount")
    number_of_month = fields.Integer(string="Number OF Month")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('approved', 'Approved')], default="draft")
    installment_lines_created = fields.Boolean(default=False, string="Installment Lines Created")
    loan_installment_line_ids = fields.One2many('loan.installment.line', 'loan_installment_line_id',
                                                string="loan installment line ids")

    @api.onchange('installment_amount')
    def _onchange_installment_amount(self):
        if self.installment_amount:
            self.number_of_month = int(self.loan_amount / self.installment_amount)

    @api.onchange('number_of_month')
    def _onchange_number_of_month(self):
        if self.number_of_month:
            self.installment_amount = self.loan_amount / self.number_of_month

    def loan_confirm(self):
        self.state = 'confirm'

    def loan_approved(self):
        self.ensure_one()
        if not self.installment_lines_created:
            if self.number_of_month:
                if not self.deduction_date:
                    raise UserError(_("Deduction date is not set!"))
                installment_lines = []
                deduction_date_str = self.deduction_date.strftime('%Y-%m-%d')  # Convert deduction_date to string
                date = datetime.strptime(deduction_date_str, '%Y-%m-%d') + timedelta(
                    days=30)  # Add one month to the deduction date
                for i in range(self.number_of_month):
                    installment_lines.append((0, 0, {
                        'date': date,
                        'amount': self.installment_amount,
                        'paid': False,
                        'deposit': 0.0
                    }))
                    date += timedelta(days=31)  # Add one month to the previous date

                self.loan_installment_line_ids = installment_lines
                self.installment_lines_created = True
        else:
            raise UserError(_("Installment is created !!"))
        self.state = 'approved'

    # def loan_approved(self):
    #     self.ensure_one()
    #     if not self.installment_lines_created:
    #         if self.number_of_month:
    #             installment_lines = []
    #             deduction_date_str = self.deduction_date.strftime('%Y-%m-%d')  # Convert deduction_date to string
    #             date = datetime.strptime(deduction_date_str, '%Y-%m-%d') + timedelta(
    #                 days=30)  # Add one month to the deduction date
    #             for i in range(self.number_of_month):
    #                 installment_line = self.env['loan.installment.line'].create({
    #                     'date': date,
    #                     'amount': self.installment_amount,
    #                     'paid': False,
    #                     'loan_installment_line_id': self.id,
    #                 })
    #                 installment_lines.append(installment_line.id)
    #                 date += timedelta(days=31)  # Add one month to the previous date
    #
    #             self.loan_installment_line_ids = [(6, 0, installment_lines)]
    #             self.installment_lines_created = True
    #     else:
    #         raise UserError(_("Installment is already created!"))
    #     self.state = 'approved'

    # def loan_approved(self):
    #     self.ensure_one()
    #     if not self.installment_lines_created:
    #         if self.number_of_month:
    #             installment_lines = self.env['loan.installment.line']
    #             deduction_date_str = self.deduction_date.strftime('%Y-%m-%d')  # Convert deduction_date to string
    #             date = datetime.strptime(deduction_date_str, '%Y-%m-%d') + timedelta(
    #                 days=30)  # Add one month to the deduction date
    #             for i in range(self.number_of_month):
    #                 installment_line = self.env['loan.installment.line'].create({
    #                     'date': date,
    #                     'amount': self.installment_amount,
    #                     'paid': False,
    #                     'loan_installment_line_id': self.id,
    #                 })
    #                 installment_lines += installment_line
    #                 date += timedelta(days=31)  # Add one month to the previous date
    #             self.loan_installment_line_ids = installment_lines
    #             self.installment_lines_created = True
    #     else:
    #         raise UserError(_("Installment is already created!"))
    #     self.state = 'approved'

    def clear_installment_lines(self):
        self.loan_installment_line_ids.unlink()


class LoanInstallmentLine(models.Model):
    _name = 'loan.installment.line'
    _description = 'this model for loan installment line'

    date = fields.Date(string="Date", readonly=True)
    amount = fields.Float(string="Amount", readonly=True)
    paid = fields.Boolean(default=False, string="Paid", readonly=True)
    deposit = fields.Float(string="Deposit")
    loan_installment_line_id = fields.Many2one('loan.loan', string="Loan installment Line iD")
