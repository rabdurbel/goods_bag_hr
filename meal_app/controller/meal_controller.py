from odoo import http
from odoo.http import request
import json
import logging

_logger = logging.getLogger(__name__)


class MealController(http.Controller):

    @http.route('/meal_punch', type='http', auth='none', methods=['POST'], csrf=False, cors='*')
    def meal_punch(self, **kwargs):
        """Handle meal punch requests - creates meal record and prints token"""
        try:
            employee_id = kwargs.get('employee_id')
            if not employee_id:
                return json.dumps({
                    'status': 'error',
                    'message': 'Employee ID is required'
                })

            _logger.info(f"Processing meal punch for employee ID: {employee_id}")

            # Create meal record using the model method
            meal_model = request.env['meal.meal'].sudo()
            meal_record = meal_model.create_meal_on_punch(employee_id)

            if meal_record:
                employee_name = meal_record.employee.name if meal_record.employee else f"ID: {employee_id}"
                response_data = {
                    'status': 'success',
                    'message': f'Meal punch successful for {employee_name}',
                    'employee_name': employee_name,
                    'employee_id': employee_id,
                    'meal_id': meal_record.id,
                    'token_printed': meal_record.token_printed,
                    'punch_time': meal_record.punch_time.strftime(
                        "%Y-%m-%d %H:%M:%S") if meal_record.punch_time else None
                }
                _logger.info(f"Meal punch successful for {employee_name}")
            else:
                response_data = {
                    'status': 'error',
                    'message': 'Failed to create meal record or employee not found'
                }

            return json.dumps(response_data)

        except Exception as e:
            _logger.error(f"Error in meal_punch: {e}")
            return json.dumps({
                'status': 'error',
                'message': f'Error processing punch: {str(e)}'
            })

    @http.route('/test_meal_print/<employee_id>', type='http', auth='user', methods=['GET'])
    def test_meal_print(self, employee_id):
        """Test endpoint to create meal record and print token"""
        try:
            _logger.info(f"Test meal print for employee ID: {employee_id}")

            meal_model = request.env['meal.meal']
            meal_record = meal_model.create_meal_on_punch(employee_id)

            if meal_record:
                return f"Success: Meal record created (ID: {meal_record.id}) and token printed: {meal_record.token_printed}"
            else:
                return "Error: Failed to create meal record"

        except Exception as e:
            _logger.error(f"Error in test_meal_print: {e}")
            return f"Error: {str(e)}"

    @http.route('/retry_print/<int:meal_id>', type='http', auth='user', methods=['POST'])
    def retry_print_token(self, meal_id):
        """Retry printing token for a specific meal record"""
        try:
            meal_record = request.env['meal.meal'].browse(meal_id)
            if not meal_record.exists():
                return json.dumps({
                    'status': 'error',
                    'message': 'Meal record not found'
                })

            success = meal_record.retry_print_token()

            if success:
                return json.dumps({
                    'status': 'success',
                    'message': 'Token printed successfully'
                })
            else:
                return json.dumps({
                    'status': 'error',
                    'message': 'Failed to print token'
                })

        except Exception as e:
            _logger.error(f"Error in retry_print_token: {e}")
            return json.dumps({
                'status': 'error',
                'message': f'Error: {str(e)}'
            })