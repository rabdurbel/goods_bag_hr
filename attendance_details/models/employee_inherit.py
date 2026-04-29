from odoo import models, fields, api


class EmployeeInherit(models.Model):
    _inherit = 'hr.employee'

    employee_shift = fields.Boolean(string="Employee Shift", default=False)
    employee_weekend_eligible = fields.Boolean(string="Special Weekend", default=False)
    employee_weekend_ids = fields.One2many('employee.weekend.days', 'employee_weekend_id', string="employee_weekend_ids")
    employee_shift_ids = fields.One2many('work.shift.assign', 'employee_shift_id', string="shift ids")
    ot_eligible = fields.Boolean(string='OT Applicable', default=False)
    ot_rate_type = fields.Selection([('fixed', 'Fixed'), ('basic', 'Basic'), ('gross', 'Gross') , ('compliance', 'Compliance')], string="OT Rate Type")
    ot_hour_rate = fields.Float(string="OT Rate")

    @api.onchange('ot_rate_type')
    def ot_rate_calculation(self):
        for rec in self:
            if rec.ot_eligible and rec.ot_rate_type == 'basic':
                rec.ot_hour_rate = ((rec.contract_id.wage * 0.6) / 26) / 8
            elif rec.ot_eligible and rec.ot_rate_type == 'gross':
                rec.ot_hour_rate = ((rec.contract_id.wage * 0.6) / 26) / 8
            elif rec.ot_eligible and rec.ot_rate_type == 'fixed':
                rec.ot_hour_rate = rec.ot_hour_rate
            elif rec.ot_eligible and rec.ot_rate_type == 'compliance':
                rec.ot_hour_rate = ((((rec.contract_id.wage -1850)/1.5)/ 208) * 2)


class EmployeeWorkShiftAssign(models.Model):
    _name = 'work.shift.assign'
    _description = "Work Shift"

    employee_shift_id = fields.Many2one('hr.employee',string="Shift id")
    shift_name = fields.Many2one('employee.work.shift', string="Shift Name")
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")


class EmployeeWeekendDays(models.Model):
    _name = 'employee.weekend.days'
    _description = "Weekend days"

    employee_weekend_id = fields.Many2one('hr.employee',string="emp id")
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    friday = fields.Boolean(default=True, string="Friday")
    saturday = fields.Boolean(string="Saturday")
    sunday = fields.Boolean(string="Sunday")
    monday = fields.Boolean(string="Monday")
    tuesday = fields.Boolean(string="Tuesday")
    wednesday = fields.Boolean(string="Wednesday")
    thursday = fields.Boolean(string="Thursday")