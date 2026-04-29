from odoo import models, fields, api
from dateutil.relativedelta import relativedelta
from odoo.exceptions import ValidationError

class HrJob(models.Model):
    _inherit = 'hr.job'



class SalaryIncrement(models.Model):
    _name = 'salary.increment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Salary Increment"
    _rec_name = 'employee_id'

    emp_id = fields.Char(string="ID")
    employee_id = fields.Many2one('hr.employee', compute='_compute_employee_id', string="Employee", store=True)
    company_id = fields.Many2one(related='employee_id.company_id', string="Company", store=True)
    contract_id = fields.Many2one('hr.contract', string="Contract", ondelete='cascade', compute='_compute_contract_id', store=True)
    promotion_status = fields.Selection([('no', 'No'),('increment','Increment'), ('promotion', 'Promotion'),('promotion-increment', 'Promotion-Increment'),('demotion', 'Demotion')], default='', string="Promotion Status")
    job_id = fields.Many2one(related='employee_id.job_id', string="Designation", store=True)
    previous_promoted_date = fields.Date(string="Last Promoted Date")
    promoted_job_id = fields.Many2one('hr.job', string="Promoted Designation", store=True, domain="[('company_id', '=', company_id)]")
    previous_increment_amount = fields.Float(string="Last Increment")
    last_increment_effective_date = fields.Date(string="Last Increment Effective Date")
    increment_amount = fields.Float(string="Increment Amount")
    previous_salary = fields.Float(string="Previous Salary", compute='_compute_previous_salary', store=True)
    salary = fields.Float(string="Salary", compute='_compute_salary', store=True)
    increment_date = fields.Date(string="Increment Date")
    effective_date = fields.Date(string="Effective Date")
    applied_date = fields.Date(string="Applied Date")
    end_date = fields.Date(string="End Date")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm')], default='draft', string="Status")

    @api.depends('increment_amount')
    def _compute_salary(self):
        for record in self:
            if record.increment_amount:
                record.salary = record.previous_salary + record.increment_amount


    @api.depends('emp_id')
    def _compute_employee_id(self):
        for record in self:
            if record.emp_id:
                # Search for employee using the most common ID fields
                employee = self.env['hr.employee'].search([
                    ('employee_id_serial', '=', record.emp_id),
                ], limit=1)
                record.employee_id = employee
            else:
                record.employee_id = False

    @api.depends('contract_id')
    def _compute_previous_salary(self):
        """Compute previous_salary as the current wage from the contract."""
        for record in self:
            record.previous_salary = record.contract_id.wage if record.contract_id else 0.0


    @api.depends('employee_id')
    def _compute_contract_id(self):
        for record in self:
            if record.employee_id:
                # Get the running contract for this employee (typically where state is 'open')
                contract = self.env['hr.contract'].search([
                    ('employee_id', '=', record.employee_id.id),
                    ('state', '=', 'open')
                ], limit=1)
                record.contract_id = contract
            else:
                record.contract_id = False


    def action_confirm(self):
        for record in self:
            if not record.previous_salary and record.contract_id:
                record.previous_salary = record.contract_id.wage

            record.state = 'confirm'
            if record.contract_id and record.salary > 0:
                record.contract_id.wage = record.salary
            if (record.promotion_status == 'promotion' or record.promotion_status == 'promotion-increment') and record.promoted_job_id:
                # Create promotion history
                self.env['bay.hr.employee.promotion.demotion.history'].create({
                    'employee_id': record.employee_id.id,
                    'to_designation': record.promoted_job_id.id,
                    'type': 'promotion',
                    'effective_date': record.effective_date or fields.Date.today(),
                })
                # Update employee's job position
                record.employee_id.write({
                    'job_id': record.promoted_job_id.id,
                })

class SalaryIncrementHistory(models.Model):
    _inherit = 'hr.contract'

    salary_increment_ids = fields.One2many(
        'salary.increment',
        'contract_id',
        string='Salary Increments',
        help='Yearly salary increment history for this contract.'
    )
