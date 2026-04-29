from odoo import fields, models, api
from odoo.exceptions import ValidationError


class EmployeeInheritForApproval(models.Model):
    _inherit = 'hr.employee'

    approver_line_ids = fields.One2many('approver.line', 'approver_line_id', string="Approvers", tracking=True, )


class ApproverLine(models.Model):
    _name = 'approver.line'
    _description = "Approver assign"

    employee_approver = fields.Many2one('hr.employee', string="Employee")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('validate1', 'Department'),
        ('hr', 'HR'),
        ('unit', 'Unit'),
        ('management', 'Management'),
        ('validate', 'Validated'),
        ('refuse', 'Refused'),
        ('cancel', 'Cancelled'),
    ], string='Status', copy=False, tracking=True, default='validate1')
    approver_line_id = fields.Many2one('hr.employee', string="approver line id")

    def confirm_approver(self):
        for record in self:
            if record.employee_approver:
                users = self.env['res.users'].search([('login', '=', record.employee_approver.work_email)])
                print("users  ", users)
                for user in users:
                    # Check if the approver_line_id is not already in responsible_for_employee
                    if record.approver_line_id and record.approver_line_id not in user.responsible_for_employee:
                        # Update responsible_for_employee with approver_line_id
                        user.write({'responsible_for_employee': [(4, record.approver_line_id.id)]})
                        # Send a web notification to the current user
                        record.env['bus.bus'].sendone(
                            (record._cr.dbname, 'res.users', user.id),
                            {'type': 'simple_notification', 'title': 'Success',
                             'message': 'Responsible employee updated successfully.'}
                        )
        return {
            'effect': {
                'fadeout': 'slow',
                'message': 'Responsible employee updated successfully.',
                'type': 'rainbow_man',
            }
        }


class UsersInheritApprover(models.Model):
    _inherit = 'res.users'

    responsible_for_employee = fields.Many2many('hr.employee', string="Responsible For")
