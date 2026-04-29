from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import datetime


class EmployeeMeal(models.TransientModel):
    _name = 'employee.meal.wizard'
    _description = 'Employee meal wizard'
    _order = 'id desc'  # Default ordering

    company_name = fields.Many2one('res.company', string="Company", required=True, tracking=True)
    employee = fields.Many2many('hr.employee', string="Employees", required=True, tracking=True)
    meal_date = fields.Date(string="Meal Date", required=True, default=fields.Date.context_today, tracking=True)
    meal_qty = fields.Integer(string="Meal Qty", required=True, tracking=True, default=1)


    def action_generate_pdf(self):
        """Create or update meal records for employees and generate PDF tokens."""
        if self.meal_qty <= 0:
            raise UserError("Meal quantity must be greater than 0")

        tokens = []
        token_number = 1  # Start from 1 or can be based on last token globally
        now_utc = fields.Datetime.now()
        for emp in self.employee:
            # Search for existing meal entry for this employee on this date
            existing_meal = self.env['meal.meal'].search([
                ('employee_id', '=', emp.id),
                ('meal_date_from', '=', self.meal_date),
            ], limit=1)

            if existing_meal:
                # Update existing record
                existing_meal.write({
                    'meal_qty': existing_meal.meal_qty + self.meal_qty,
                    'token_printed': True,
                })
            else:
                # Create new record
                self.env['meal.meal'].create({
                    'employee': emp.id,
                    'employee_id': emp.employee_id_serial,
                    'meal_date_from': self.meal_date,
                    'meal_date_to': self.meal_date,
                    'meal_qty': self.meal_qty,
                    'token_printed': True,
                })
            user_now = fields.Datetime.context_timestamp(self.env.user, now_utc)
            # Generate tokens for this employee
            for _ in range(self.meal_qty):
                tokens.append({
                    'company_name': self.company_name.name,
                    'employee_id': emp.employee_id_serial,
                    'employee_name': emp.name,
                    'date_str': self.meal_date.strftime('%d-%b-%Y'),
                    'time_str': user_now.strftime('%I:%M %p'),
                    'token_number': token_number,
                })
                token_number += 1

        # Prepare data for PDF rendering
        report_data = {
            'doc_ids': self.ids,
            'doc_model': 'employee.meal.wizard',
            'tokens': tokens,
            'company_name': self.company_name.name,
            'meal_date': self.meal_date.strftime('%d-%b-%Y'),
        }
        print("Report Data:", report_data)
        return self.env.ref('meal_app.action_employee_meal_token').report_action(
            self,
            data=report_data
        )

