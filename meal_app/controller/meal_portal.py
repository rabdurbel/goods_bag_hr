from odoo.http import request
from odoo import http
import calendar
from datetime import datetime, timedelta

class MealAttendanceController(http.Controller):

    def _prepare_home_portal_values(self):
        rtn = super(MealPortal, self)._prepare_home_portal_values()
        rtn['meal_counts'] = request.env['meal.meal'].search_count([])
        print("meal=========", rtn)
        return rtn

    @http.route(['/my/meal'], type='http', website=True)
    def mealListView(self, **kw):
        meals = request.env['meal.meal'].search([])
        print(meals)
        return request.render("meal_app.meal_list_view_portal", {'meals': meals})

    @http.route('/meal/attendance', type='http', auth='user', website=True)
    def meal_attendance(self, **kwargs):
        # Get current year and month
        now = datetime.now()
        year = now.year
        month = now.month
        # Get number of days in current month
        num_days = calendar.monthrange(year, month)[1]
        days = list(range(1, num_days + 1))
        # Get all employees
        employees = request.env['hr.employee'].sudo().search([])
        employee_data = []
        for emp in employees:
            emp_id = emp.employee_id_serial or emp.id
            employee_data.append({
                'name': emp.name,
                'id': emp_id,
                'total': 0,  # Placeholder for total meals
            })
        return request.render('meal_app.meal_attendance_page', {
            'employees': employee_data,
            'days': days,
            'current_month': now.strftime('%B %Y'),
        })

    @http.route('/meal', type='http', auth='user', website=True)
    def meal_attendance(self, **kwargs):
        # Get current year and month
        now = datetime.now()
        year = now.year
        month = now.month
        # Get number of days in current month
        num_days = calendar.monthrange(year, month)[1]
        days = list(range(1, num_days + 1))
        # Get the logged-in user's employee record
        user = request.env.user
        employee = request.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
        employee_data = []
        if employee:
            emp_id = employee.employee_id_serial or employee.id
            employee_data.append({
                'name': employee.name,
                'id': emp_id,
                'total': 0,  # Placeholder for total meals
            })
        return request.render('meal_app.employee_meal_post__page', {
            'employees': employee_data,
            'days': days,
            'current_month': now.strftime('%B %Y'),
        })