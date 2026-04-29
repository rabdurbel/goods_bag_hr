from odoo import models, fields, api


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    api_url = fields.Char(string='API URL', config_parameter='realtime_attendance.api_url', help='Enter your attendance machine api url here.')
    username = fields.Char(string='User Name', config_parameter='realtime_attendance.username', help='Enter your API user name here.')
    password = fields.Char(string='Password', config_parameter='realtime_attendance.password', help='Enter your API password here.')