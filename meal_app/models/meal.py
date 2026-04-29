from odoo import models, fields, api, _
from datetime import datetime
import logging
_logger = logging.getLogger(__name__)   
from odoo.exceptions import ValidationError

class Meal(models.Model):
    _name = 'meal.meal'
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee",  compute='_compute_employee_id', store=True)
    employee_id = fields.Char(string="ID", store=True,)
    company = fields.Many2one(related='employee.company_id', string="Company", store=True, readonly=True)
    canteen = fields.Many2one(related='employee.contract_id.meal_canteen_id', string="Canteen", store=True, readonly=True)
    meal_date_from = fields.Date(string="Date From")
    meal_date_to = fields.Date(string="Date To")
    meal_qty = fields.Integer(string="Total Meal")
    per_meal_cost = fields.Float(string="Per Meal Cost")
    meal_cost = fields.Float(string="Total")
    company_contribution = fields.Float(string="Company Contribution")
    emp_contribution = fields.Float(string="Employee Contribution")
    punch_time = fields.Datetime(string="Punch Time", default=fields.Datetime.now)
    token_printed = fields.Boolean(string="Token Printed", default=False)

    @api.depends('employee_id')
    def _compute_employee_id(self):
        for record in self:
            if record.employee_id:
                employee = self.env['hr.employee'].search([('employee_id_serial', '=', record.employee_id)],limit=1)
                record.employee = employee
            else:
                record.employee = False

    @api.model
    def create(self, vals):
        # Check for existing record for the same employee on the same date
        if vals.get('employee_id') and vals.get('meal_date_from'):
            existing_record = self.search([
                ('employee_id', '=', vals['employee_id']),
                ('meal_date_from', '=', vals['meal_date_from'])
            ], limit=1)
            if existing_record:
                raise ValidationError(_("A meal record already exists for employee %s on date %s") %
                                      (vals['employee_id'], vals['meal_date_from']))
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

    # @api.model
    # def create(self, vals):
    #     # Perform standard create operations
    #     record = super(Meal, self).create(vals)
    #     # Update the fields based on employee_id if present
    #     if record.employee_id:
    #         employee = self.env['hr.employee'].search([('employee_id_serial', '=', record.employee_id)], limit=1)
    #         if employee:
    #             record.write({
    #                 'employee': employee.id,
    #                 'company': employee.company_id.id,
    #             })
    #     return record


