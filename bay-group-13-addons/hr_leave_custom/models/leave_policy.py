from odoo import fields, models, api


class LeavePolicy(models.Model):
    _name = 'leave.policy'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Leave Policy'
    _rec_name = 'leave_name'

    leave_name = fields.Many2one('hr.leave.type', string="Leave Name")
    policy = fields.Text(string="Policy", tracking=True)
