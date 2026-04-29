from odoo import fields, models, api


class LeaveAllocation(models.Model):
    _inherit = 'hr.leave.allocation'
    _description = "leave allocation"

    validate_to = fields.Date(string="Validate To")
    validate_from = fields.Date(string="Validate From")
    allocated_hour = fields.Float(string="Allocated hour")
    number_of_hours_display = fields.Float('Number of Hours Display', compute='_compute_number_of_hours_display',
                                           store=True)

    @api.depends('allocated_hour')
    def _compute_number_of_hours_display(self):
        for rec in self:
            if rec.allocated_hour > 0:
                rec.number_of_hours_display = rec.allocated_hour


