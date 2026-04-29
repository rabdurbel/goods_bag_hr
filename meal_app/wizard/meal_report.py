from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime
from dateutil.relativedelta import relativedelta
from collections import defaultdict


class MealReportWizard(models.TransientModel):
    _name = 'meal.report.wizard'
    _description = 'Meal Report Wizard'

    date_from = fields.Date(string='Date From', required=True)
    date_to = fields.Date(string='Date To', required=True)
    company_id = fields.Many2one('res.company', string='Company')

    def action_generate_report(self):
        self.ensure_one()

        # Validate date range
        if self.date_from > self.date_to:
            raise UserError(_("End date cannot be before start date."))

        # Get meal records and prepare report data
        report_data = self._prepare_report_data()

        # Return PDF report action directly
        return self.action_generate_pdf(report_data)

    def _prepare_report_data(self):
        data = {
            'employee_data': [],
            'guest_data': [],
            'date_wise_summary': [],
            'total_employee_meals': 0,
            'total_guest_meals': 0,
            'grand_total': 0,
            'date_from': self.date_from.strftime('%d/%m/%Y') if self.date_from else '',
            'date_to': self.date_to.strftime('%d/%m/%Y') if self.date_to else '',
            'company_name': self.company_id.name if self.company_id else 'All Companies',
            'current_date': fields.Date.today().strftime('%d/%m/%Y'),
        }

        domain = [
            ('meal_date_from', '>=', self.date_from),
            ('meal_date_to', '<=', self.date_to)
        ]
        company_domain = [
            ('meal_date', '>=', self.date_from),
            ('meal_date', '<=', self.date_to)
        ]

        if self.company_id:
            domain.append(('company', '=', self.company_id.id))
            company_domain.append(('company_name', '=', self.company_id.id))

        employee_meals = self.env['meal.meal'].search(domain)
        company_meals = self.env['company.meal'].search(company_domain)

        if not employee_meals and not company_meals:
            raise UserError(_('No records found for the selected criteria.'))

        date_meal_qty = defaultdict(int)
        for meal in employee_meals:
            date = meal.meal_date_from
            date_meal_qty[date] += meal.meal_qty
            data['employee_data'].append({
                'employee_id': meal.employee_id or '',
                'employee_name': meal.employee.name if meal.employee else '',
                'company': meal.company.name if meal.company else '',
                'date_from': meal.meal_date_from.strftime('%d/%m/%Y') if meal.meal_date_from else '',
                'date_to': meal.meal_date_to.strftime('%d/%m/%Y') if meal.meal_date_to else '',
                'meal_qty': meal.meal_qty,
            })

        date_guest_qty = defaultdict(int)
        for meal in company_meals:
            date = meal.meal_date
            date_guest_qty[date] += meal.meal_qty
            data['guest_data'].append({
                'company': meal.company_name.name if meal.company_name else '',
                'date': meal.meal_date.strftime('%d/%m/%Y') if meal.meal_date else '',
                'meal_qty': meal.meal_qty,
                'per_meal_cost': meal.per_meal_cost,
                'total_cost': meal.meal_cost,
            })

        all_dates = set(date_meal_qty.keys()).union(set(date_guest_qty.keys()))
        data['date_wise_summary'] = sorted([
            {
                'date': date.strftime('%d/%m/%Y') if date else '',
                'employee_meals': date_meal_qty.get(date, 0),
                'guest_meals': date_guest_qty.get(date, 0),
                'total': date_meal_qty.get(date, 0) + date_guest_qty.get(date, 0)
            }
            for date in all_dates
        ], key=lambda x: x['date'])

        data['total_employee_meals'] = sum(date_meal_qty.values())
        data['total_guest_meals'] = sum(date_guest_qty.values())
        data['grand_total'] = data['total_employee_meals'] + data['total_guest_meals']

        return data

    # def action_generate_pdf(self, report_data):
    #     print("Generating PDF with report data:", report_data)
    #     return self.env.ref('meal_app.action_meal_pdf_report').report_action(
    #         self,
    #         data={'form': report_data}  # Odoo expects data nested under 'form' key
    #     )

    def action_generate_pdf(self, report_data):
        print("Generating PDF with report data:", report_data)
        return {
            'type': 'ir.actions.report',
            'report_name': 'meal_app.meal_pdf_report_template',
            'report_type': 'qweb-pdf',
            'data': {'report_data': report_data},  # Changed from 'form' to 'report_data'
            'context': self.env.context
        }




