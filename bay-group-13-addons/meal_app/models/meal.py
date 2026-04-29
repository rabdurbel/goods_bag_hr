from odoo import models, fields, api


class Meal(models.Model):
    _name = 'meal.meal'
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee",  required=True)
    employee_id = fields.Char(string="ID", store=True,)
    company = fields.Many2one(related='employee.company_id', string="Company", store=True, readonly=True)
    meal_date_from = fields.Date(string="Date From")
    meal_date_to = fields.Date(string="Date To")
    meal_qty = fields.Integer(string="Total Meal")
    per_meal_cost = fields.Float(string="Per Meal Cost")
    meal_cost = fields.Float(string="Total")
    company_contribution = fields.Float(string="Company Contribution")
    emp_contribution = fields.Float(string="Employee Contribution")

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            employee = self.env['hr.employee'].search([('employee_id_serial', '=', self.employee_id)], limit=1)
            if employee:
                self.employee = employee.id

    @api.model
    def create(self, vals):
        # Perform standard create operations
        record = super(Meal, self).create(vals)
        # Update the fields based on employee_id if present
        if record.employee_id:
            employee = self.env['hr.employee'].search([('employee_id_serial', '=', record.employee_id)], limit=1)
            if employee:
                record.write({
                    'employee': employee.id,
                    'company': employee.company_id.id,
                })
        return record
