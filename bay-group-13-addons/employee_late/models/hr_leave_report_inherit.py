from odoo import api, fields, models


class HrLeaveInherit(models.Model):
    _inherit = 'hr.leave'

    request_date_from = fields.Date()
    request_date_to = fields.Date()

