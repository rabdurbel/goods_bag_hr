from odoo import fields, models, http
from datetime import datetime
from odoo.http import request
import logging
_logger = logging.getLogger(__name__)
from . api_utils import authenticate_token
import json
import logging
import secrets

class HRMSMobileAPI(http.Controller):
    def json_response(self, status="success", code=200, message="OK", data=None):
        return {
            "status": status,
            "code": code,
            "message": message,
            "data": data or {}
        }

    @http.route('/api/v1/login', type='json', auth='none', methods=['POST'], csrf=False)
    def login(self):
        data = request.jsonrequest  # ✅ Correct way to access JSON payload

        login = data.get('login')
        password = data.get('password')
        db = data.get('db') or request.session.db

        if not login or not password or not db:
            return self.json_response("error", 400, "Missing credentials")

        uid = request.session.authenticate(db, login, password)
        if not uid:
            return self.json_response("error", 401, "Invalid login")

        token = secrets.token_urlsafe(40)
        token_record = request.env['api.session.token'].sudo().create({
            'user_id': uid,
            'token': token,
        })

        user = request.env['res.users'].sudo().browse(uid)
        return self.json_response(data={
            "token": token,
            "user_id": uid,
            "name": user.name,
            "email": user.login,
            "created_at": token_record.created_at,
            "expires_at": token_record.expires_at,
            "active": token_record.active,
        })

    @http.route('/api/login', type='json', auth='none', methods=['POST'], csrf=False)
    def mobile_login(self, **kwargs):
        try:
            # Get request data
            data = request.jsonrequest

            # Validate required fields
            if not data or 'login' not in data or 'password' not in data:
                return {
                    'status': 'error',
                    'message': 'Missing login or password',
                    'code': 400
                }

            login = data['login']
            password = data['password']
            db = data.get('db') or request.session.db

            if not db:
                return {
                    'status': 'error',
                    'message': 'Database not specified',
                    'code': 400
                }

            # Authenticate
            try:
                uid = request.session.authenticate(db, login, password)
                if not uid:
                    _logger.warning("Login failed for user: %s", login)
                    return {
                        'status': 'error',
                        'message': 'Invalid credentials',
                        'code': 401
                    }

                # Get user details
                user = request.env['res.users'].sudo().browse(uid)
                return {
                    'status': 'success',
                    'user_id': uid,
                    'name': user.name,
                    'email': user.login,
                    'db': db,
                    'code': 200
                }

            except Exception as auth_error:
                _logger.error("Authentication error: %s", str(auth_error))
                return {
                    'status': 'error',
                    'message': 'Authentication failed',
                    'code': 401
                }

        except BadRequest:
            _logger.error("Bad request received")
            return {
                'status': 'error',
                'message': 'Invalid request format',
                'code': 400
            }
        except Exception as e:
            _logger.error("Login error: %s", str(e))
            return {
                'status': 'error',
                'message': 'Internal server error',
                'code': 500
            }

    @http.route('/api/leave-types', type='json', auth='user', methods=['POST'], csrf=False)
    def get_leave_types(self):
        try:
            user = request.env.user
            if not user or user.id == request.env.ref('base.public_user').id:
                return {'status': 'error', 'message': 'Unauthorized', 'code': 401}

            leave_types = request.env['hr.leave.type'].sudo().search_read([], ['name', 'allocation_type'])
            return {'status': 'success', 'data': leave_types, 'code': 200}

        except Exception as e:
            return {'status': 'error', 'message': str(e), 'code': 500}

    @http.route('/api/attendance', type='json', auth='user', methods=['POST'], csrf=False)
    def get_attendance(self):
        try:
            employee = request.env.user.employee_id
            if not employee:
                return {'status': 'error', 'message': 'No employee linked to user', 'code': 404}

            records = request.env['hr.attendance'].sudo().search([
                ('employee_id', '=', employee.id)
            ], order='check_in desc', limit=10)

            data = [{
                'check_in': r.check_in,
                'check_out': r.check_out,
            } for r in records]

            return {'status': 'success', 'data': data, 'code': 200}

        except Exception as e:
            return {'status': 'error', 'message': str(e), 'code': 500}

    @http.route('/api/model/<string:model_name>/search', type='json', auth='user', methods=['POST'], csrf=False)
    def get_model_data(self, model_name, **kwargs):
        try:
            domain = kwargs.get('domain', [])
            fields = kwargs.get('fields', ['name'])
            limit = kwargs.get('limit', 20)

            model = request.env[model_name]
            data = model.sudo().search_read(domain, fields, limit=limit)

            return {'status': 'success', 'data': data, 'code': 200}

        except Exception as e:
            return {'status': 'error', 'message': str(e), 'code': 500}

    @http.route('/api/v1/attendance', type='json', auth='none', methods=['GET'], csrf=False)
    @authenticate_token
    def get_attendance(self):
        try:
            user = request.token_user
            employee = request.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
            if not employee:
                return self.json_response("error", 404, "Employee record not found")

            # Get current year
            current_year = datetime.now().year

            # Query attendance data
            attendance_data = request.env['hr.attendance'].sudo().search([
                ('employee_id', '=', employee.id),
                ('check_in', '>=', f'{current_year}-01-01 00:00:00'),
                ('check_in', '<=', f'{current_year}-12-31 23:59:59'),
            ], order='check_in asc')

            # Organize by month
            monthly_attendance = {}
            for attendance in attendance_data:
                check_in_date = fields.Datetime.from_string(attendance.check_in)
                month_key = check_in_date.strftime("%m-%Y")

                if month_key not in monthly_attendance:
                    monthly_attendance[month_key] = []

                monthly_attendance[month_key].append({
                    "date": check_in_date.strftime("%Y-%m-%d"),
                    "check_in": attendance.check_in,
                    "check_out": attendance.check_out,
                    "worked_hours": attendance.worked_hours,
                    "late_check_in": attendance.late_check_in,
                    "ot_hour": attendance.ot_hour,
                    "late_approve": attendance.late_approve,
                    "late_adjusted": attendance.late_adjusted,
                })

            return self.json_response(data={
                "employee_id": employee.id,
                "employee_name": employee.name,
                "year": current_year,
                "attendance": monthly_attendance
            })

        except Exception as e:
            _logger.exception("Error in get_attendance")
            return self.json_response("error", 500, "Internal server error")