from odoo import models, fields, api


class BulkLeaveAllocation(models.TransientModel):
    _name = 'bulk.leave.allocation'
    _description = "bulk leave allocation"

    company = fields.Many2one('res.company', string="Company")
    leave_type = fields.Many2one('hr.leave.type', string="Leave Type")
    duration = fields.Float(string="Leave Duration Hour")
    duration_day = fields.Integer(string="Leave Days")
    validate_from = fields.Date(string="Validate From")
    validate_to = fields.Date(string="Validate To")

    def create_bulk_leave_allocations(self):
        # Fetch all employees in the selected company with open contracts
        employees = self.env['hr.employee'].search([('company_id', '=', self.company.id),
                                                    ('contract_id.state', '=', 'open')])
        # Loop through each employee and create or skip leave allocation
        created_allocations = []
        for employee in employees:
            # Check if leave allocation already exists for the given parameters
            existing_allocation = self.env['hr.leave.allocation'].search([
                ('employee_id', '=', employee.id),
                ('holiday_status_id', '=', self.leave_type.id),
                ('validate_from', '<=', self.validate_to),
                ('validate_to', '>=', self.validate_from),
            ])
            print("existing_allocation ", existing_allocation)
            if not existing_allocation:
                # Leave allocation does not exist, create a new one
                leave_allocation_vals = {
                    'name': self.leave_type.name,
                    'employee_id': employee.id,
                    'holiday_type': 'employee',
                    'holiday_status_id': self.leave_type.id,
                    'allocation_type': 'regular',
                    'allocated_hour': self.duration if self.duration > 0 else 0.0,
                    'validate_from': self.validate_from,
                    'validate_to': self.validate_to,
                }
                print("leave_allocation_vals ", leave_allocation_vals)
                leave_allocation = self.env['hr.leave.allocation'].create(leave_allocation_vals)
        return {'type': 'ir.actions.act_window_close'}

