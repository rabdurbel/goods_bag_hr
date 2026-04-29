from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import datetime


class GuestMeal(models.TransientModel):
    _name = 'guest.meal.wizard'
    _description = 'New Model Description'
    _order = 'id desc'  # Default ordering

    company_name = fields.Many2one('res.company', string="Company", required=True, tracking=True)
    meal_date = fields.Date(string="Meal Date", required=True, default=fields.Date.context_today, tracking=True)
    meal_qty = fields.Integer(string="Meal Qty", required=True, tracking=True)


    def action_generate_pdf(self):
        """Generate a PDF report for meal tokens and create/update record in company.meal."""
        if self.meal_qty <= 0:
            raise UserError("Meal quantity must be greater than 0")

        # Check for existing record for this company and date
        meal_record = self.env['company.meal'].search([
            ('company_name', '=', self.company_name.id),
            ('meal_date', '=', self.meal_date)
        ], limit=1)

        # Determine starting token number
        if meal_record:
            start_token = meal_record.meal_qty + 1
            # Update existing record
            meal_record.write({
                'meal_qty': meal_record.meal_qty + self.meal_qty,
                'token_printed': True,
            })
        else:
            start_token = 1
            # Create new record
            meal_record = self.env['company.meal'].create({
                'company_name': self.company_name.id,
                'meal_date': self.meal_date,
                'meal_qty': self.meal_qty,
                'per_meal_cost': 0.0,
                'meal_cost': 0.0,
                'company_contribution': 0.0,
                'token_printed': True,
            })

        # Prepare token data
        tokens = []
        now_utc = fields.Datetime.now()
        user_now = fields.Datetime.context_timestamp(self.env.user, now_utc)
        for token_num in range(start_token, start_token + self.meal_qty):
            tokens.append({
                'company_name': self.company_name.name,
                'date_str': self.meal_date.strftime('%d-%b-%Y'),
                'time_str': user_now.strftime('%I:%M %p'),
                'token_number': token_num,
            })

        # Prepare report data
        report_data = {
            'doc_ids': self.ids,
            'doc_model': 'guest.meal.wizard',
            'tokens': tokens,
            'company_name': self.company_name.name,
            'meal_date': self.meal_date.strftime('%d-%b-%Y'),
        }

        return self.env.ref('meal_app.action_meal_token_report').report_action(
            self,
            data=report_data
        )


