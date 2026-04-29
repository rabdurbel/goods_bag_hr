from odoo import models, fields, api


class LeaveInherit(models.Model):
    _inherit = 'hr.leave'

    state = fields.Selection([
        ('draft', 'To Submit'),
        ('cancel', 'Cancelled'),
        ('confirm', 'To Approve'),
        ('refuse', 'Refused'),
        ('validate1', 'Department'),  # Add a new value
        ('validate', 'HR'),  # Rename an existing value
        ('unit', 'Unit'),
    ], string='Status', readonly=True, copy=False, tracking=True, default='draft')
