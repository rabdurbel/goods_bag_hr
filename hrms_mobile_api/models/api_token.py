from odoo import models, api, fields
from datetime import datetime, timedelta
import pytz


class ApiSessionToken(models.Model):
    _name = 'api.session.token'
    _description = 'API Session Token'

    user_id = fields.Many2one('res.users', required=True)
    token = fields.Char(required=True, index=True)
    created_at = fields.Datetime(default=lambda self: self._get_current_dhaka_time())
    expires_at = fields.Datetime()
    active = fields.Boolean(default=True, compute='_compute_active_status', store=True)  # Add this field
    last_active = fields.Datetime()

    def _get_current_dhaka_time(self):
        """Helper method to get current Dhaka time as string"""
        dhaka_tz = pytz.timezone('Asia/Dhaka')
        return fields.Datetime.to_string(datetime.now(dhaka_tz))

    @api.depends('expires_at')
    def _compute_active_status(self):
        dhaka_tz = pytz.timezone('Asia/Dhaka')
        now_dhaka = datetime.now(dhaka_tz)
        for record in self:
            if record.expires_at:
                expires_dhaka = fields.Datetime.from_string(record.expires_at).replace(tzinfo=pytz.UTC).astimezone(
                    dhaka_tz)
                record.active = expires_dhaka > now_dhaka
            else:
                record.active = True

    @api.model
    def create(self, vals):
        if not vals.get('expires_at'):
            dhaka_tz = pytz.timezone('Asia/Dhaka')
            dhaka_dt = datetime.now(dhaka_tz) + timedelta(minutes=1)
            vals['expires_at'] = fields.Datetime.to_string(dhaka_dt)
        return super().create(vals)

    @api.model
    def _cron_expire_tokens(self):
        """Cron job to expire tokens"""
        dhaka_tz = pytz.timezone('Asia/Dhaka')
        now_dhaka = datetime.now(dhaka_tz)
        expired_tokens = self.search([
            ('active', '=', True),
            ('expires_at', '<=', fields.Datetime.to_string(now_dhaka))
        ])
        expired_tokens.write({'active': False})

    def check_token_validity(self):
        """Method to manually check token validity"""
        self._compute_active_status()
        return self.active