from odoo import models, fields, api
from datetime import datetime
from calendar import month_name, monthrange
from odoo.exceptions import ValidationError,UserError


class FundTransferRtgs(models.TransientModel):
    _name = 'fund.transfer.rtgs'
    _description = "Fund Transfer Through RTGS"

    employee = fields.Many2one('hr.employee', string="Employee")
    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)
    # debit account details
    debit_account_name = fields.Char(string="Account Name", default="Aziz Tannery Unit-2 Limited")
    debit_account_number = fields.Char(string="Account Number", default="ERQ A/C NO: 0121200000167")
    debit_bank_name = fields.Char(string="Name Of Bank", default="One Bank PLC")
    debit_branch_name = fields.Char(string="Name of Branch", default="Karwan Bazar Branch")
    # credit account details
    credit_account_number = fields.Char(string="Account Number", related="employee.s_bank_account_no",store=True)
    credit_bank_name = fields.Char(string="Name Of Bank", related="employee.s_bank_name.name",store=True)
    credit_branch_name = fields.Char(string="Name of Branch")
    routing_number = fields.Char(string="Routing number")
    swift_code = fields.Char(string="SWIF", default="SBINBDDHXXX")
    reason = fields.Char(string="Purpose", default="Salary for the month of ")
    amount = fields.Float(string="Amount")
    date = fields.Date(string="Date")


    @api.onchange('month_selection', 'year')
    def _onchange_month_year(self):
        if self.month_selection and self.year:
            month_index = int(self.month_selection)
            # Calculate date_from and date_to based on selected month and year
            _, last_day = monthrange(int(self.year), month_index)
            self.date_from = f"{self.year}-{month_index:02d}-01"
            self.date_to = f"{self.year}-{month_index:02d}-{last_day}"

    def _compute_employee_amount(self):
        """Compute the amount for the employee from foreign.salary.bida."""
        for record in self:
            # Search the foreign.salary.bida model for matching employee and date range
            foreign_salary = self.env['foreign.salary.bida'].search([
                ('employee', '=', record.employee.id),
                ('salary_month', '>=', record.date_from),
                ('salary_month', '<=', record.date_to)
            ])
            # Sum the net pay for the matching records
            record.amount = sum(foreign_salary.mapped('net_pay'))

    @api.onchange('employee', 'date_from', 'date_to')
    def _onchange_employee_dates(self):
        """Automatically compute the amount when employee or date range changes."""
        if self.employee and self.date_from and self.date_to:
            self._compute_employee_amount()

    def action_transfer_funds(self):
        if not self.credit_account_number or not self.credit_bank_name:
            raise UserError("Credit Account details are incomplete. Please select an employee with valid bank details.")
        # Prepare the data dictionary to pass to the report template
        data = {
            'debit_account_name': self.debit_account_name,
            'debit_account_number': self.debit_account_number,
            'debit_bank_name': self.debit_bank_name,
            'debit_branch_name': self.debit_branch_name,
            'credit_account_name': self.employee.name,
            'credit_account_number': self.credit_account_number,
            'credit_bank_name': self.credit_bank_name,
            'credit_branch_name': self.credit_branch_name,
            'routing_number': self.routing_number,
            'swift_code': self.swift_code,
            'amount': self.amount,
            'reason': self.reason,
            'date': self.date.strftime('%d-%m-%Y'),
        }
        # Generate the report and return the action
        return self.env.ref('corporate_hr_reports.fund_transfer_report_rtgs').report_action(self, data=data)
