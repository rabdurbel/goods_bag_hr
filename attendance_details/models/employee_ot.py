from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime


class EmployeeOt(models.Model):
    _name = 'employee.ot'
    _description = "Employee OT"

    employee_id = fields.Char(string="ID", store=True)
    employee = fields.Many2one('hr.employee', string="Employee", store=True)
    # employee_id = fields.Char(related='employee.employee_id_serial', string="ID", store=True, )
    employee_dept = fields.Many2one(related='employee.department_id', string="Department", store=True, )
    emp_company = fields.Many2one(related='employee.company_id', string="Company", store=True, readonly=True)
    cost_center_company = fields.Many2one(related='employee.contract_id.cost_center', string="Cost center Company")
    ot_date = fields.Date(string="OT Date")
    ot_date_to = fields.Date(string="OT Date To")
    ot_hour = fields.Float(string="OT Hour")
    remarks = fields.Char(string="Remarks")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('validated', 'Validated')], string="Status",
                             default='draft')

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            employee = self.env['hr.employee'].search([('employee_id_serial', '=', self.employee_id)], limit=1)
            if employee:
                self.employee = employee.id

    @api.model
    def create(self, vals):
        # Perform standard create operations
        record = super(EmployeeOt, self).create(vals)
        # Update the fields based on employee_id if present
        if record.employee_id:
            employee = self.env['hr.employee'].search([('employee_id_serial', '=', record.employee_id)], limit=1)
            if employee:
                record.write({
                    'employee': employee.id,
                    'employee_dept': employee.department_id.id,
                    'emp_company': employee.company_id.id,
                    'cost_center_company': employee.contract_id.cost_center.id,
                })
        return record

    def action_confirm_ot(self):
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'confirm' or record.state == 'validated':
                raise ValidationError(_("This record is already approved!"))
            record.write({'state': 'confirm'})

    def action_validated_ot(self):
        selected_records = self.env.context.get('active_ids', [])
        for record in self.browse(selected_records):
            if record.state == 'validated':
                raise ValidationError(_("This record is already approved!"))
            record.write({'state': 'validated'})
