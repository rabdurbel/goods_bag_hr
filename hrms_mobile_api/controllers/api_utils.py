from odoo.http import request
from odoo import fields
from datetime import datetime
import pytz
from functools import wraps

# def authenticate_token(token):
#     Token = request.env['api.session.token'].sudo()
#     record = Token.search([('token', '=', token), ('active', '=', True)], limit=1)
#     if not record:
#         return None
#
#     dhaka_tz = pytz.timezone('Asia/Dhaka')
#
#     # Convert expires_at to Dhaka timezone for comparison
#     expires_at_dt = fields.Datetime.from_string(record.expires_at).replace(tzinfo=pytz.UTC)
#     expires_at_dhaka = expires_at_dt.astimezone(dhaka_tz)
#
#     # Get current Dhaka time
#     now_dhaka = datetime.now(dhaka_tz)
#
#     if expires_at_dhaka < now_dhaka:
#         record.write({'active': False})
#         return None
#
#     # Update last active timestamp in Dhaka time
#     record.write({'last_active': fields.Datetime.to_string(now_dhaka)})
#     return record.user_id

def authenticate_token(func):
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        token = request.httprequest.headers.get('Authorization')
        if not token:
            return self.json_response("error", 401, "No token provided")

        token = token.replace("Bearer ", "")
        token_record = request.env['api.session.token'].sudo().search([
            ('token', '=', token),
            ('active', '=', True)
        ], limit=1)

        if not token_record or not token_record.user_id:
            return self.json_response("error", 401, "Invalid or expired token")

        request.uid = token_record.user_id.id
        request.token_user = token_record.user_id  # Attach user for use in controller
        return func(self, *args, **kwargs)
    return wrapper
