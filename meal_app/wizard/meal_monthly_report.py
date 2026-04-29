# -*- coding: utf-8 -*-
from odoo import api, fields, models
from datetime import timedelta, datetime
import base64
import io
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

class MealMonthlyReport(models.TransientModel):
    """ This model represents meal.monthly.report."""
    _name = 'meal.monthly.report'
    _description = 'MealMonthlyReport'

    date_from = fields.Date(string='Date From', required=True)
    date_to = fields.Date(string='Date To', required=True)
    employee_ids = fields.Many2many('hr.employee', string='Employees')
    company_id = fields.Many2one('res.company', string='Company')

    def action_print_report(self):
        """ This method is used to print the meal monthly report."""
        data = {
            'date_from': self.date_from,
            'date_to': self.date_to,
            'employee_ids': self.employee_ids.ids,
            'company_id': self.company_id.id,
        }
        report_data = self.get_report_data(data)
        print('report_data :', report_data)
        return self.env.ref('meal_app.meal_monthly_report_template_action').report_action(self, data={'report_data': report_data})

    # def get_report_data(self, data):
    #     """Generate optimized report data structure"""
    #     date_from = data['date_from']
    #     date_to = data['date_to']
    #     employee_ids = data.get('employee_ids', [])
    #     company_id = data.get('company_id')
    #
    #     # Generate date range
    #     from_date = fields.Date.from_string(date_from)
    #     to_date = fields.Date.from_string(date_to)
    #     date_range = []
    #     current_date = from_date
    #     while current_date <= to_date:
    #         date_range.append(current_date)
    #         current_date += timedelta(days=1)
    #
    #     # Get company meal data
    #     company_meal_domain = [
    #         ('meal_date', '>=', date_from),
    #         ('meal_date', '<=', date_to)
    #     ]
    #     if company_id:
    #         company_meal_domain.append(('company_name', '=', company_id))
    #
    #     company_meals = self.env['company.meal'].search(company_meal_domain)
    #
    #     # Prepare company meal data by date and company
    #     company_meal_data = {}
    #     for meal in company_meals:
    #         company_id = meal.company_name.id
    #         company_name = meal.company_name.name
    #         meal_date_str = fields.Date.to_string(meal.meal_date)
    #
    #         if company_id not in company_meal_data:
    #             company_meal_data[company_id] = {
    #                 'company_name': company_name,
    #                 'daily_meals': [0] * len(date_range),
    #                 'total_meal': 0,
    #                 'total_amount': 0,
    #                 'company_contribution': 0
    #             }
    #
    #         # Find the index for this date in date_range
    #         try:
    #             meal_date = fields.Date.from_string(meal_date_str)
    #             idx = date_range.index(meal_date)
    #             company_meal_data[company_id]['daily_meals'][idx] += meal.meal_qty
    #             company_meal_data[company_id]['total_meal'] += meal.meal_qty
    #             company_meal_data[company_id]['total_amount'] += meal.meal_cost
    #             company_meal_data[company_id]['company_contribution'] += meal.company_contribution
    #         except ValueError:
    #             pass
    #
    #     # Convert company_meal_data to list for template
    #     company_meal_list = []
    #     for company_id, comp_data in company_meal_data.items():
    #         company_meal_list.append({
    #             'company_name': comp_data['company_name'],
    #             'daily_meals': comp_data['daily_meals'],
    #             'total_meal': comp_data['total_meal'],
    #             'total_amount': comp_data['total_amount'],
    #             'company_contribution': comp_data['company_contribution'],
    #             'is_company_meal': True  # Flag to identify company meals in template
    #         })
    #     # Meal domain for employee
    #     domain = [
    #         ('meal_date_from', '<=', date_to),
    #         ('meal_date_to', '>=', date_from)
    #     ]
    #     if employee_ids:
    #         domain.append(('employee', 'in', employee_ids))
    #     if company_id:
    #         domain.append(('company', '=', company_id))
    #
    #     meals = self.env['meal.meal'].search(domain)
    #     employee_ids_with_meals = meals.mapped('employee.id')
    #
    #     # Employee domain
    #     employee_domain = [('id', 'in', employee_ids_with_meals)]
    #     if company_id:
    #         employee_domain.append(('company_id', '=', company_id))
    #     all_employees = self.env['hr.employee'].search(employee_domain)
    #
    #     # Prepare data
    #     employee_meal_data = {}
    #     for employee in all_employees:
    #         employee_meal_data[employee.id] = {
    #             'employee': employee,
    #             'daily_meals': [0] * len(date_range),
    #             'total_meal': 0,
    #             'total_amount': 0,
    #             'employee_contribution': 0,
    #             'company_contribution': 0,
    #             'show_daily_breakdown': True,  # Default to showing daily breakdown
    #             'canteen_id': employee.contract_id.meal_canteen_id.id if employee.contract_id and employee.contract_id.meal_canteen_id else None,
    #             'cost_center': employee.contract_id.cost_center if employee.contract_id else False # Get cost center from contract
    #         }
    #
    #     # Count meal records per employee to determine who should show daily breakdown
    #     employee_meal_count = {}
    #     for meal in meals:
    #         employee_id = meal.employee.id
    #         if employee_id not in employee_meal_count:
    #             employee_meal_count[employee_id] = 0
    #         employee_meal_count[employee_id] += 1
    #
    #     # Get all unique canteen IDs from employees
    #     canteen_ids = list(set([data['canteen_id'] for data in employee_meal_data.values() if data['canteen_id']]))
    #
    #     # Get meal configurations for all canteens for the selected period
    #     meal_configs = self.env['meal.config'].search([
    #         ('canteen', 'in', canteen_ids),
    #         ('meal_month', '>=', date_from),
    #         ('meal_month', '<=', date_to)
    #     ])
    #
    #     # Create a dictionary for quick lookup: {canteen_id: meal_config}
    #     meal_config_dict = {}
    #     for config in meal_configs:
    #         meal_config_dict[config.canteen.id] = config
    #
    #     # For canteens without config in the period, get their latest config
    #     missing_canteens = set(canteen_ids) - set(meal_config_dict.keys())
    #     if missing_canteens:
    #         latest_configs = self.env['meal.config'].search([
    #             ('canteen', 'in', list(missing_canteens))
    #         ], order='meal_month desc')
    #
    #         # Get the latest config for each canteen
    #         for canteen_id in missing_canteens:
    #             latest_config = latest_configs.filtered(lambda c: c.canteen.id == canteen_id)
    #             if latest_config:
    #                 meal_config_dict[canteen_id] = latest_config[0]
    #
    #     # Process meals
    #     for meal in meals:
    #         employee_id = meal.employee.id
    #         if employee_id not in employee_meal_data:
    #             continue
    #
    #         meal_start = max(fields.Date.from_string(meal.meal_date_from), from_date)
    #         meal_end = min(fields.Date.from_string(meal.meal_date_to), to_date)
    #         meal_days = (meal_end - meal_start).days + 1
    #
    #         if meal_days <= 0:
    #             continue
    #
    #         # If employee has only one meal record, don't show daily breakdown
    #         if employee_meal_count.get(employee_id, 0) == 1:
    #             employee_meal_data[employee_id]['show_daily_breakdown'] = False
    #             employee_meal_data[employee_id]['total_meal'] += meal.meal_qty
    #         else:
    #             # Show daily breakdown for multiple records
    #             current = meal_start
    #             while current <= meal_end:
    #                 try:
    #                     idx = date_range.index(current)
    #                     employee_meal_data[employee_id]['daily_meals'][idx] += 1
    #                     employee_meal_data[employee_id]['total_meal'] += 1
    #                 except ValueError:
    #                     pass
    #                 current += timedelta(days=1)
    #
    #     # Calculate financial data based on employee's canteen rates
    #     for employee_id in employee_meal_data:
    #         employee_data = employee_meal_data[employee_id]
    #         total_meal = employee_data['total_meal']
    #         canteen_id = employee_data['canteen_id']
    #
    #         # Get rates for this employee's canteen
    #         if canteen_id and canteen_id in meal_config_dict:
    #             meal_config = meal_config_dict[canteen_id]
    #             meal_rate = meal_config.meal_rate
    #             employee_rate = meal_config.employee_rate
    #             company_rate = meal_config.company_rate
    #         else:
    #             # Fallback to default rates if no canteen config found
    #             meal_rate = 0.0
    #             employee_rate = 0.0
    #             company_rate = 0.0
    #
    #         employee_data['meal_rate'] = meal_rate
    #         employee_data['employee_rate'] = employee_rate
    #         employee_data['company_rate'] = company_rate
    #         employee_data['total_amount'] = total_meal * meal_rate
    #         employee_data['employee_contribution'] = total_meal * employee_rate
    #         employee_data['company_contribution'] = total_meal * company_rate
    #
    #     # Prepare final structure grouped by company (but showing cost center as company name)
    #     report_data = {
    #         'date_from': date_from,
    #         'date_to': date_to,
    #         'date_range': [d.strftime('%Y-%m-%d') for d in date_range],
    #         'date_range_display': [d.strftime('%d') for d in date_range],
    #         'companies': [],
    #         'company_meals': company_meal_list,  # Add company meals data
    #         'total_days': len(date_range),
    #         'total_meals': 0.0,
    #         'total_amount': 0.0,
    #         'total_employee_contribution': 0.0,
    #         'total_company_contribution': 0.0,
    #         'total_company_meals': sum(comp['total_meal'] for comp in company_meal_list),  # Total company meals
    #         'total_company_meal_amount': sum(comp['total_amount'] for comp in company_meal_list),
    #         # Total company meal amount
    #         # Remove global rates since they vary by employee
    #     }
    #
    #     # Group employees by cost center instead of company
    #     cost_center_groups = {}
    #     for employee_id, data in employee_meal_data.items():
    #         employee = data['employee']
    #         # Get cost center from employee's contract
    #         # cost_center = employee.contract_id.cost_center if employee.contract_id else False
    #         # cost_center_id = cost_center.id if cost_center else 0
    #         # cost_center_name = cost_center.name if cost_center else 'No Cost Center'
    #         # Always use cost center from contract, fallback to employee's company if no cost center
    #         cost_center = data['cost_center']
    #         if cost_center:
    #             cost_center_id = cost_center.id
    #             cost_center_name = cost_center.name
    #         else:
    #             # Fallback to employee's company if no cost center defined in contract
    #             cost_center_id = employee.company_id.id
    #             cost_center_name = employee.company_id.name
    #         if cost_center_id not in cost_center_groups:
    #             cost_center_groups[cost_center_id] = {
    #                 'cost_center_name': cost_center_name,
    #                 'employees': [],
    #                 'total_meals': 0.0,
    #                 'total_amount': 0.0,
    #                 'total_employee_contribution': 0.0,
    #                 'total_company_contribution': 0.0,
    #             }
    #
    #         # Add employee to cost center group
    #         cost_center_groups[cost_center_id]['employees'].append({
    #             'employee': employee,
    #             'daily_meals': data['daily_meals'],
    #             'total_meal': data['total_meal'],
    #             'total_amount': data['total_amount'],
    #             'employee_contribution': data['employee_contribution'],
    #             'company_contribution': data['company_contribution'],
    #             'show_daily_breakdown': data['show_daily_breakdown'],
    #             'meal_rate': data.get('meal_rate', 0.0),  # Add individual rates
    #             'employee_rate': data.get('employee_rate', 0.0),
    #             'company_rate': data.get('company_rate', 0.0),
    #         })
    #
    #     # Convert cost center groups to the expected company structure
    #     sl_no = 1
    #     for cost_center_id, cost_center_data in cost_center_groups.items():
    #         company_block = {
    #             'company_name': cost_center_data['cost_center_name'],
    #             'employees': [],
    #             'company_total_meals': 0.0,
    #             'company_total_amount': 0.0,
    #             'company_employee_contribution': 0.0,
    #             'company_company_contribution': 0.0,
    #         }
    #
    #         for emp_data in cost_center_data['employees']:
    #             employee = emp_data['employee']
    #
    #             # For employees with daily breakdown, show rounded values
    #             # For employees without daily breakdown, show empty daily meals
    #             daily_meals = [round(qty, 2) for qty in emp_data['daily_meals']] if emp_data[
    #                 'show_daily_breakdown'] else []
    #
    #             company_block['employees'].append({
    #                 'sl': sl_no,
    #                 'name': employee.name,
    #                 'designation': employee.job_id.name if employee.job_id else '',
    #                 'daily_meals': daily_meals,
    #                 'total_meal': round(emp_data['total_meal'], 2),
    #                 'total_amount': round(emp_data['total_amount'], 2),
    #                 'employee_contribution': round(emp_data['employee_contribution'], 2),
    #                 'company_contribution': round(emp_data['company_contribution'], 2),
    #                 'show_daily_breakdown': emp_data['show_daily_breakdown'],
    #                 'meal_rate': emp_data.get('meal_rate', 0.0),  # Pass individual rates
    #                 'employee_rate': emp_data.get('employee_rate', 0.0),
    #                 'company_rate': emp_data.get('company_rate', 0.0),
    #             })
    #
    #             # Update totals
    #             company_block['company_total_meals'] += round(emp_data['total_meal'], 2)
    #             company_block['company_total_amount'] += round(emp_data['total_amount'], 2)
    #             company_block['company_employee_contribution'] += round(emp_data['employee_contribution'], 2)
    #             company_block['company_company_contribution'] += round(emp_data['company_contribution'], 2)
    #
    #             report_data['total_meals'] += round(emp_data['total_meal'], 2)
    #             report_data['total_amount'] += round(emp_data['total_amount'], 2)
    #             report_data['total_employee_contribution'] += round(emp_data['employee_contribution'], 2)
    #             report_data['total_company_contribution'] += round(emp_data['company_contribution'], 2)
    #             sl_no += 1
    #         report_data['companies'].append(company_block)
    #
    #     return report_data

    def get_report_data(self, data):
        """Generate optimized report data structure"""
        date_from = data['date_from']
        date_to = data['date_to']
        employee_ids = data.get('employee_ids', [])
        company_id = data.get('company_id')

        # Generate date range
        from_date = fields.Date.from_string(date_from)
        to_date = fields.Date.from_string(date_to)
        date_range = []
        current_date = from_date
        while current_date <= to_date:
            date_range.append(current_date)
            current_date += timedelta(days=1)

        # Get company meal data - FIXED: Only get company meals for selected company
        company_meal_domain = [
            ('meal_date', '>=', date_from),
            ('meal_date', '<=', date_to)
        ]
        if company_id:
            company_meal_domain.append(('company_name', '=', company_id))

        company_meals = self.env['company.meal'].search(company_meal_domain)

        # Prepare company meal data by date and company
        company_meal_data = {}
        for meal in company_meals:
            meal_company_id = meal.company_name.id
            company_name = meal.company_name.name
            meal_date_str = fields.Date.to_string(meal.meal_date)

            if meal_company_id not in company_meal_data:
                company_meal_data[meal_company_id] = {
                    'company_name': company_name,
                    'daily_meals': [0] * len(date_range),
                    'total_meal': 0,
                    'total_amount': 0,
                    'company_contribution': 0
                }

            # Find the index for this date in date_range
            try:
                meal_date = fields.Date.from_string(meal_date_str)
                idx = date_range.index(meal_date)
                company_meal_data[meal_company_id]['daily_meals'][idx] += meal.meal_qty
                company_meal_data[meal_company_id]['total_meal'] += meal.meal_qty
                company_meal_data[meal_company_id]['total_amount'] += meal.meal_cost
                company_meal_data[meal_company_id]['company_contribution'] += meal.company_contribution
            except ValueError:
                pass

        # Convert company_meal_data to list for template
        company_meal_list = []
        for meal_company_id, comp_data in company_meal_data.items():
            company_meal_list.append({
                'company_name': comp_data['company_name'],
                'daily_meals': comp_data['daily_meals'],
                'total_meal': comp_data['total_meal'],
                'total_amount': comp_data['total_amount'],
                'company_contribution': comp_data['company_contribution'],
                'is_company_meal': True
            })

        # Meal domain for employee - FIXED: Proper company filtering
        domain = [
            ('meal_date_from', '<=', date_to),
            ('meal_date_to', '>=', date_from)
        ]
        if employee_ids:
            domain.append(('employee', 'in', employee_ids))
        if company_id:
            domain.append(('company', '=', company_id))

        meals = self.env['meal.meal'].search(domain)
        employee_ids_with_meals = meals.mapped('employee.id')

        # Employee domain - FIXED: Proper company filtering
        employee_domain = [('id', 'in', employee_ids_with_meals)]
        if company_id:
            employee_domain.append(('company_id', '=', company_id))

        all_employees = self.env['hr.employee'].search(employee_domain)

        # Prepare data
        employee_meal_data = {}
        for employee in all_employees:
            employee_meal_data[employee.id] = {
                'employee': employee,
                'daily_meals': [0] * len(date_range),
                'total_meal': 0,
                'total_amount': 0,
                'employee_contribution': 0,
                'company_contribution': 0,
                'show_daily_breakdown': True,
                'canteen_id': employee.contract_id.meal_canteen_id.id if employee.contract_id and employee.contract_id.meal_canteen_id else None,
                'cost_center': employee.contract_id.cost_center if employee.contract_id else False,
                'employee_company_id': employee.company_id.id  # Store employee's company
            }

        # Count meal records per employee to determine who should show daily breakdown
        employee_meal_count = {}
        for meal in meals:
            employee_id = meal.employee.id
            if employee_id not in employee_meal_count:
                employee_meal_count[employee_id] = 0
            employee_meal_count[employee_id] += 1

        # Get all unique canteen IDs from employees
        canteen_ids = list(set([data['canteen_id'] for data in employee_meal_data.values() if data['canteen_id']]))

        # Get meal configurations for all canteens for the selected period
        meal_configs = self.env['meal.config'].search([
            ('canteen', 'in', canteen_ids),
            ('meal_month', '>=', date_from),
            ('meal_month', '<=', date_to)
        ])

        # Create a dictionary for quick lookup: {canteen_id: meal_config}
        meal_config_dict = {}
        for config in meal_configs:
            meal_config_dict[config.canteen.id] = config

        # For canteens without config in the period, get their latest config
        missing_canteens = set(canteen_ids) - set(meal_config_dict.keys())
        if missing_canteens:
            latest_configs = self.env['meal.config'].search([
                ('canteen', 'in', list(missing_canteens))
            ], order='meal_month desc')

            # Get the latest config for each canteen
            for canteen_id in missing_canteens:
                latest_config = latest_configs.filtered(lambda c: c.canteen.id == canteen_id)
                if latest_config:
                    meal_config_dict[canteen_id] = latest_config[0]

        # Process meals
        for meal in meals:
            employee_id = meal.employee.id
            if employee_id not in employee_meal_data:
                continue

            meal_start = max(fields.Date.from_string(meal.meal_date_from), from_date)
            meal_end = min(fields.Date.from_string(meal.meal_date_to), to_date)
            meal_days = (meal_end - meal_start).days + 1

            if meal_days <= 0:
                continue
            # Calculate daily meal quantity (distribute total meal_qty across the days)
            daily_meal_qty = meal.meal_qty / meal_days if meal_days > 0 else meal.meal_qty
            # =========== CHANGED: Always process daily breakdown ===========
            # Always show daily breakdown for all meal records
            current = meal_start
            while current <= meal_end:
                try:
                    idx = date_range.index(current)
                    employee_meal_data[employee_id]['daily_meals'][idx] += daily_meal_qty
                    employee_meal_data[employee_id]['total_meal'] += daily_meal_qty
                except ValueError:
                    pass
                current += timedelta(days=1)

            # Track if this is a single meal record
            employee_meal_data[employee_id]['is_single_meal_record'] = (employee_meal_count.get(employee_id, 0) == 1)
            # =========== END CHANGED SECTION ===========
            # If employee has only one meal record, don't show daily breakdown
            # But still distribute the meals across the date range for calculation
            # if employee_meal_count.get(employee_id, 0) == 1:
            #     employee_meal_data[employee_id]['show_daily_breakdown'] = False
            #     # Still need to calculate daily distribution for accurate totals
            #     current = meal_start
            #     while current <= meal_end:
            #         try:
            #             idx = date_range.index(current)
            #             employee_meal_data[employee_id]['daily_meals'][idx] += daily_meal_qty
            #         except ValueError:
            #             pass
            #         current += timedelta(days=1)
            #     employee_meal_data[employee_id]['total_meal'] += meal.meal_qty
            # else:
            #     # Show daily breakdown for multiple records
            #     current = meal_start
            #     while current <= meal_end:
            #         try:
            #             idx = date_range.index(current)
            #             employee_meal_data[employee_id]['daily_meals'][idx] += daily_meal_qty
            #             employee_meal_data[employee_id]['total_meal'] += daily_meal_qty
            #         except ValueError:
            #             pass
            #         current += timedelta(days=1)

            # If employee has only one meal record, don't show daily breakdown
            # if employee_meal_count.get(employee_id, 0) == 1:
            #     employee_meal_data[employee_id]['show_daily_breakdown'] = False
            #     employee_meal_data[employee_id]['total_meal'] += meal.meal_qty
            # else:
            #     # Show daily breakdown for multiple records
            #     current = meal_start
            #     while current <= meal_end:
            #         try:
            #             idx = date_range.index(current)
            #             employee_meal_data[employee_id]['daily_meals'][idx] += 1
            #             employee_meal_data[employee_id]['total_meal'] += 1
            #         except ValueError:
            #             pass
            #         current += timedelta(days=1)

        # Calculate financial data based on employee's canteen rates
        for employee_id in employee_meal_data:
            employee_data = employee_meal_data[employee_id]
            total_meal = employee_data['total_meal']
            canteen_id = employee_data['canteen_id']

            # Get rates for this employee's canteen
            if canteen_id and canteen_id in meal_config_dict:
                meal_config = meal_config_dict[canteen_id]
                meal_rate = meal_config.meal_rate
                employee_rate = meal_config.employee_rate
                company_rate = meal_config.company_rate
            else:
                # Fallback to default rates if no canteen config found
                meal_rate = 0.0
                employee_rate = 0.0
                company_rate = 0.0

            employee_data['meal_rate'] = meal_rate
            employee_data['employee_rate'] = employee_rate
            employee_data['company_rate'] = company_rate
            employee_data['total_amount'] = total_meal * meal_rate
            employee_data['employee_contribution'] = total_meal * employee_rate
            employee_data['company_contribution'] = total_meal * company_rate

        # Prepare final structure
        report_data = {
            'date_from': date_from,
            'date_to': date_to,
            'date_range': [d.strftime('%Y-%m-%d') for d in date_range],
            'date_range_display': [d.strftime('%d') for d in date_range],
            'companies': [],
            'company_meals': company_meal_list,
            'total_days': len(date_range),
            'total_meals': 0.0,
            'total_amount': 0.0,
            'total_employee_contribution': 0.0,
            'total_company_contribution': 0.0,
            'total_company_meals': sum(comp['total_meal'] for comp in company_meal_list),
            'total_company_meal_amount': sum(comp['total_amount'] for comp in company_meal_list),
        }

        # FIXED: Group employees properly based on whether company is selected or not
        if company_id:
            # When company is selected: group by cost center within that company
            cost_center_groups = {}
            for employee_id, data in employee_meal_data.items():
                employee = data['employee']
                cost_center = data['cost_center']

                if cost_center:
                    group_key = f"cost_center_{cost_center.id}"
                    group_name = cost_center.name
                else:
                    # No cost center, use a default group for this company
                    group_key = f"no_cost_center_{employee.company_id.id}"
                    group_name = f"{employee.company_id.name} - No Cost Center"

                if group_key not in cost_center_groups:
                    cost_center_groups[group_key] = {
                        'group_name': group_name,
                        'employees': [],
                        'total_meals': 0.0,
                        'total_amount': 0.0,
                        'total_employee_contribution': 0.0,
                        'total_company_contribution': 0.0,
                    }

                cost_center_groups[group_key]['employees'].append({
                    'employee': employee,
                    'daily_meals': data['daily_meals'],
                    'total_meal': data['total_meal'],
                    'total_amount': data['total_amount'],
                    'employee_contribution': data['employee_contribution'],
                    'company_contribution': data['company_contribution'],
                    'show_daily_breakdown': data['show_daily_breakdown'],
                    'is_single_meal_record': data.get('is_single_meal_record', False),  # =========== ADDED ===========
                    'meal_rate': data.get('meal_rate', 0.0),
                    'employee_rate': data.get('employee_rate', 0.0),
                    'company_rate': data.get('company_rate', 0.0),
                })
        else:
            # When no company is selected: group by company first, then by cost center within each company
            company_groups = {}
            for employee_id, data in employee_meal_data.items():
                employee = data['employee']
                company_id = data['employee_company_id']
                company_name = employee.company_id.name
                cost_center = data['cost_center']

                # First level: Group by company
                if company_id not in company_groups:
                    company_groups[company_id] = {
                        'company_name': company_name,
                        'cost_center_groups': {},
                    }

                # Second level: Group by cost center within company
                if cost_center:
                    cost_center_key = f"cost_center_{cost_center.id}"
                    cost_center_name = cost_center.name
                else:
                    cost_center_key = "no_cost_center"
                    cost_center_name = "No Cost Center"

                if cost_center_key not in company_groups[company_id]['cost_center_groups']:
                    company_groups[company_id]['cost_center_groups'][cost_center_key] = {
                        'group_name': cost_center_name,
                        'employees': [],
                        'total_meals': 0.0,
                        'total_amount': 0.0,
                        'total_employee_contribution': 0.0,
                        'total_company_contribution': 0.0,
                    }

                company_groups[company_id]['cost_center_groups'][cost_center_key]['employees'].append({
                    'employee': employee,
                    'daily_meals': data['daily_meals'],
                    'total_meal': data['total_meal'],
                    'total_amount': data['total_amount'],
                    'employee_contribution': data['employee_contribution'],
                    'company_contribution': data['company_contribution'],
                    'show_daily_breakdown': data['show_daily_breakdown'],
                    'is_single_meal_record': data.get('is_single_meal_record', False),  # =========== ADDED ===========
                    'meal_rate': data.get('meal_rate', 0.0),
                    'employee_rate': data.get('employee_rate', 0.0),
                    'company_rate': data.get('company_rate', 0.0),
                })

            # Flatten the structure for the template
            cost_center_groups = {}
            for company_id, company_data in company_groups.items():
                for cost_center_key, cost_center_data in company_data['cost_center_groups'].items():
                    group_key = f"{company_id}_{cost_center_key}"
                    cost_center_groups[group_key] = {
                        'group_name': f"{company_data['company_name']} - {cost_center_data['group_name']}",
                        'employees': cost_center_data['employees'],
                        'total_meals': cost_center_data['total_meals'],
                        'total_amount': cost_center_data['total_amount'],
                        'total_employee_contribution': cost_center_data['total_employee_contribution'],
                        'total_company_contribution': cost_center_data['total_company_contribution'],
                    }

        # Convert groups to the expected company structure
        sl_no = 1
        for group_key, group_data in cost_center_groups.items():
            company_block = {
                'company_name': group_data['group_name'],
                'employees': [],
                'company_total_meals': 0.0,
                'company_total_amount': 0.0,
                'company_employee_contribution': 0.0,
                'company_company_contribution': 0.0,
            }

            for emp_data in group_data['employees']:
                employee = emp_data['employee']

                # daily_meals = [round(qty, 2) for qty in emp_data['daily_meals']] if emp_data[
                #     'show_daily_breakdown'] else []
                # =========== CHANGED: Always include daily meals ===========
                daily_meals = [round(qty, 2) for qty in emp_data['daily_meals']]
                company_block['employees'].append({
                    'sl': sl_no,
                    'name': employee.name,
                    'designation': employee.job_id.name if employee.job_id else '',
                    'daily_meals': daily_meals,
                    'total_meal': round(emp_data['total_meal'], 2),
                    'total_amount': round(emp_data['total_amount'], 2),
                    'employee_contribution': round(emp_data['employee_contribution'], 2),
                    'company_contribution': round(emp_data['company_contribution'], 2),
                    'show_daily_breakdown': emp_data['show_daily_breakdown'],
                    'is_single_meal_record': emp_data.get('is_single_meal_record', False),# =========== ADDED ===========
                    'meal_rate': emp_data.get('meal_rate', 0.0),
                    'employee_rate': emp_data.get('employee_rate', 0.0),
                    'company_rate': emp_data.get('company_rate', 0.0),
                })

                # Update totals
                company_block['company_total_meals'] += round(emp_data['total_meal'], 2)
                company_block['company_total_amount'] += round(emp_data['total_amount'], 2)
                company_block['company_employee_contribution'] += round(emp_data['employee_contribution'], 2)
                company_block['company_company_contribution'] += round(emp_data['company_contribution'], 2)

                report_data['total_meals'] += round(emp_data['total_meal'], 2)
                report_data['total_amount'] += round(emp_data['total_amount'], 2)
                report_data['total_employee_contribution'] += round(emp_data['employee_contribution'], 2)
                report_data['total_company_contribution'] += round(emp_data['company_contribution'], 2)
                sl_no += 1

            # Update group totals
            group_data['total_meals'] = company_block['company_total_meals']
            group_data['total_amount'] = company_block['company_total_amount']
            group_data['total_employee_contribution'] = company_block['company_employee_contribution']
            group_data['total_company_contribution'] = company_block['company_company_contribution']

            report_data['companies'].append(company_block)

        return report_data


    # commented not used
    # def get_report_data(self, data):
    #     """Generate optimized report data structure"""
    #     date_from = data['date_from']
    #     date_to = data['date_to']
    #     employee_ids = data.get('employee_ids', [])
    #     company_id = data.get('company_id')
    #
    #     # Get meal configuration for the selected period
    #     meal_config = self.env['meal.config'].search([
    #         ('meal_month', '>=', date_from),
    #         ('meal_month', '<=', date_to)
    #     ], order='meal_month desc', limit=1)
    #
    #     # If no config found for the period, get the latest config
    #     if not meal_config:
    #         meal_config = self.env['meal.config'].search([], order='meal_month desc', limit=1)
    #
    #     meal_rate = meal_config.meal_rate if meal_config else 0.0
    #     employee_rate = meal_config.employee_rate if meal_config else 0.0
    #     company_rate = meal_config.company_rate if meal_config else 0.0
    #
    #     # Generate date range
    #     from_date = fields.Date.from_string(date_from)
    #     to_date = fields.Date.from_string(date_to)
    #     date_range = []
    #     current_date = from_date
    #     while current_date <= to_date:
    #         date_range.append(current_date)
    #         current_date += timedelta(days=1)
    #
    #     # Meal domain
    #     domain = [
    #         ('meal_date_from', '<=', date_to),
    #         ('meal_date_to', '>=', date_from)
    #     ]
    #     if employee_ids:
    #         domain.append(('employee', 'in', employee_ids))
    #     if company_id:
    #         domain.append(('company', '=', company_id))
    #
    #     meals = self.env['meal.meal'].search(domain)
    #     employee_ids_with_meals = meals.mapped('employee.id')
    #
    #     # Employee domain
    #     employee_domain = [('id', 'in', employee_ids_with_meals)]
    #     if company_id:
    #         employee_domain.append(('company_id', '=', company_id))
    #     all_employees = self.env['hr.employee'].search(employee_domain)
    #
    #     # Prepare data
    #     employee_meal_data = {}
    #     for employee in all_employees:
    #         employee_meal_data[employee.id] = {
    #             'employee': employee,
    #             'daily_meals': [0] * len(date_range),
    #             'total_meal': 0,
    #             'total_amount': 0,
    #             'employee_contribution': 0,
    #             'company_contribution': 0,
    #             'show_daily_breakdown': True  # Default to showing daily breakdown
    #         }
    #
    #     # Count meal records per employee to determine who should show daily breakdown
    #     employee_meal_count = {}
    #     for meal in meals:
    #         employee_id = meal.employee.id
    #         if employee_id not in employee_meal_count:
    #             employee_meal_count[employee_id] = 0
    #         employee_meal_count[employee_id] += 1
    #
    #     # Process meals
    #     for meal in meals:
    #         employee_id = meal.employee.id
    #         if employee_id not in employee_meal_data:
    #             continue
    #
    #         meal_start = max(fields.Date.from_string(meal.meal_date_from), from_date)
    #         meal_end = min(fields.Date.from_string(meal.meal_date_to), to_date)
    #         meal_days = (meal_end - meal_start).days + 1
    #
    #         if meal_days <= 0:
    #             continue
    #
    #         # If employee has only one meal record, don't show daily breakdown
    #         if employee_meal_count.get(employee_id, 0) == 1:
    #             employee_meal_data[employee_id]['show_daily_breakdown'] = False
    #             employee_meal_data[employee_id]['total_meal'] += meal.meal_qty
    #         else:
    #             # Show daily breakdown for multiple records
    #             current = meal_start
    #             while current <= meal_end:
    #                 try:
    #                     idx = date_range.index(current)
    #                     employee_meal_data[employee_id]['daily_meals'][idx] += 1
    #                     employee_meal_data[employee_id]['total_meal'] += 1
    #                 except ValueError:
    #                     pass
    #                 current += timedelta(days=1)
    #
    #     # Calculate financial data
    #     for employee_id in employee_meal_data:
    #         total_meal = employee_meal_data[employee_id]['total_meal']
    #         employee_meal_data[employee_id]['total_amount'] = total_meal * meal_rate
    #         employee_meal_data[employee_id]['employee_contribution'] = total_meal * employee_rate
    #         employee_meal_data[employee_id]['company_contribution'] = total_meal * company_rate
    #
    #     # Prepare final structure grouped by company (but showing cost center as company name)
    #     report_data = {
    #         'date_from': date_from,
    #         'date_to': date_to,
    #         'date_range': [d.strftime('%Y-%m-%d') for d in date_range],
    #         'date_range_display': [d.strftime('%d') for d in date_range],
    #         'companies': [],
    #         'total_days': len(date_range),
    #         'total_meals': 0.0,
    #         'total_amount': 0.0,
    #         'total_employee_contribution': 0.0,
    #         'total_company_contribution': 0.0,
    #         'meal_rate': meal_rate,
    #         'employee_rate': employee_rate,
    #         'company_rate': company_rate,
    #     }
    #
    #     # Group employees by cost center instead of company
    #     cost_center_groups = {}
    #     for employee_id, data in employee_meal_data.items():
    #         employee = data['employee']
    #         # Get cost center from employee's contract
    #         cost_center = employee.contract_id.cost_center if employee.contract_id else False
    #         cost_center_id = cost_center.id if cost_center else 0
    #         cost_center_name = cost_center.name if cost_center else 'No Cost Center'
    #
    #         if cost_center_id not in cost_center_groups:
    #             cost_center_groups[cost_center_id] = {
    #                 'cost_center_name': cost_center_name,
    #                 'employees': [],
    #                 'total_meals': 0.0,
    #                 'total_amount': 0.0,
    #                 'total_employee_contribution': 0.0,
    #                 'total_company_contribution': 0.0,
    #             }
    #
    #         # Add employee to cost center group
    #         cost_center_groups[cost_center_id]['employees'].append({
    #             'employee': employee,
    #             'daily_meals': data['daily_meals'],
    #             'total_meal': data['total_meal'],
    #             'total_amount': data['total_amount'],
    #             'employee_contribution': data['employee_contribution'],
    #             'company_contribution': data['company_contribution'],
    #             'show_daily_breakdown': data['show_daily_breakdown'],  # Add this flag
    #         })
    #
    #     # Convert cost center groups to the expected company structure
    #     sl_no = 1
    #     for cost_center_id, cost_center_data in cost_center_groups.items():
    #         company_block = {
    #             'company_name': cost_center_data['cost_center_name'],
    #             'employees': [],
    #             'company_total_meals': 0.0,
    #             'company_total_amount': 0.0,
    #             'company_employee_contribution': 0.0,
    #             'company_company_contribution': 0.0,
    #         }
    #
    #         for emp_data in cost_center_data['employees']:
    #             employee = emp_data['employee']
    #
    #             # For employees with daily breakdown, show rounded values
    #             # For employees without daily breakdown, show empty daily meals
    #             daily_meals = [round(qty, 2) for qty in emp_data['daily_meals']] if emp_data[
    #                 'show_daily_breakdown'] else []
    #
    #             company_block['employees'].append({
    #                 'sl': sl_no,
    #                 'name': employee.name,
    #                 'designation': employee.job_id.name if employee.job_id else '',
    #                 'daily_meals': daily_meals,
    #                 'total_meal': round(emp_data['total_meal'], 2),
    #                 'total_amount': round(emp_data['total_amount'], 2),
    #                 'employee_contribution': round(emp_data['employee_contribution'], 2),
    #                 'company_contribution': round(emp_data['company_contribution'], 2),
    #                 'show_daily_breakdown': emp_data['show_daily_breakdown'],  # Pass the flag
    #             })
    #
    #             # Update totals
    #             company_block['company_total_meals'] += round(emp_data['total_meal'], 2)
    #             company_block['company_total_amount'] += round(emp_data['total_amount'], 2)
    #             company_block['company_employee_contribution'] += round(emp_data['employee_contribution'], 2)
    #             company_block['company_company_contribution'] += round(emp_data['company_contribution'], 2)
    #
    #             report_data['total_meals'] += round(emp_data['total_meal'], 2)
    #             report_data['total_amount'] += round(emp_data['total_amount'], 2)
    #             report_data['total_employee_contribution'] += round(emp_data['employee_contribution'], 2)
    #             report_data['total_company_contribution'] += round(emp_data['company_contribution'], 2)
    #             sl_no += 1
    #         report_data['companies'].append(company_block)
    #
    #     return report_data

    def action_export_excel(self):
        """Export Monthly Meal Report to Excel"""
        data = {
            'date_from': self.date_from,
            'date_to': self.date_to,
            'employee_ids': self.employee_ids.ids,
            'company_id': self.company_id.id,
        }
        report_data = self.get_report_data(data)

        # Create Excel workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Meal Report"

        # Styles
        bold = Font(bold=True)
        center = Alignment(horizontal="center", vertical="center")
        header_fill = PatternFill(start_color="E6E6E6", end_color="E6E6E6", fill_type="solid")
        company_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC",
                                   fill_type="solid")  # Light yellow for company rows
        company_summary_fill = PatternFill(start_color="D9EAD3", end_color="D9EAD3",
                                           fill_type="solid")  # Light green for company summary
        thin_border = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin")
        )

        row = 1
        # Report Title
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=20)
        title_cell = ws.cell(row=row, column=1, value="Meal Monthly Report")
        title_cell.font = Font(size=14, bold=True)
        title_cell.alignment = center
        row += 2

        # Period
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=20)
        period_cell = ws.cell(row=row, column=1,
                              value=f"Period: {report_data['date_from']} to {report_data['date_to']}")
        period_cell.font = bold
        period_cell.alignment = center
        row += 1

        # Total Days
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=20)
        days_cell = ws.cell(row=row, column=1, value=f"Total Days: {report_data['total_days']}")
        days_cell.font = bold
        days_cell.alignment = center
        row += 1

        # Meal Rate Information (center aligned in one row)
        # rate_text = (
        #     f"Meal Rate: {report_data['meal_rate']}   "
        #     f"Employee Rate: {report_data['employee_rate']}   "
        #     f"Company Rate: {report_data['company_rate']}"
        # )
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=20)
        # rate_cell = ws.cell(row=row, column=1, value=rate_text)
        # rate_cell.font = bold
        # rate_cell.alignment = center
        row += 2

        # Table Header
        headers = ["SL", "Name", "Designation"] + report_data['date_range_display'] + [
            "Meals", "Total", "Emp", "Comp"
        ]
        col = 1
        for h in headers:
            cell = ws.cell(row=row, column=col, value=h)
            cell.font = bold
            cell.alignment = center
            cell.fill = header_fill
            cell.border = thin_border
            col += 1
        row += 1

        # Employee Rows
        for company_block in report_data['companies']:
            # Company Row (center align, full merge)
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(headers))
            comp_cell = ws.cell(row=row, column=1, value=company_block['company_name'])
            comp_cell.font = bold
            comp_cell.alignment = center
            comp_cell.fill = PatternFill(start_color="F0F0F0", end_color="F0F0F0", fill_type="solid")
            row += 1
            # Calculate company-wise daily totals
            company_daily_totals = [0] * len(report_data['date_range_display'])
            # Employees
            for emp in company_block['employees']:
                col = 1
                ws.cell(row=row, column=col, value=emp['sl']).border = thin_border
                col += 1
                ws.cell(row=row, column=col, value=emp['name']).border = thin_border
                col += 1
                ws.cell(row=row, column=col, value=emp['designation']).border = thin_border
                col += 1
                # =========== CHANGED: Always show daily breakdown for all employees ===========
                # Daily meals - show for all employees (removed the conditional check)
                for idx, meal_count in enumerate(emp['daily_meals']):
                    val = meal_count if meal_count > 0 else "-"
                    cell = ws.cell(row=row, column=col, value=val)
                    cell.alignment = center
                    cell.border = thin_border
                    # Add to company daily totals
                    if meal_count > 0:
                        company_daily_totals[idx] += meal_count
                    col += 1
                # =========== END CHANGED SECTION ===========
                # Daily meals - only show for employees with daily breakdown
                # if emp['show_daily_breakdown']:
                #     for idx, meal_count in enumerate(emp['daily_meals']):
                #         val = meal_count if meal_count > 0 else "-"
                #         cell = ws.cell(row=row, column=col, value=val)
                #         cell.alignment = center
                #         cell.border = thin_border
                #         # Add to company daily totals
                #         if meal_count > 0:
                #             company_daily_totals[idx] += meal_count
                #         col += 1
                # else:
                #     # Skip daily columns for employees without breakdown
                #     for _ in report_data['date_range_display']:
                #         cell = ws.cell(row=row, column=col, value="-")
                #         cell.alignment = center
                #         cell.border = thin_border
                #         col += 1

                # Totals
                ws.cell(row=row, column=col, value=emp['total_meal']).border = thin_border
                col += 1
                ws.cell(row=row, column=col, value=emp['total_amount']).border = thin_border
                col += 1
                ws.cell(row=row, column=col, value=emp['employee_contribution']).border = thin_border
                col += 1
                ws.cell(row=row, column=col, value=emp['company_contribution']).border = thin_border
                row += 1
            # Add Company Summary Row (last row for this company)
            col = 1
            # SL - leave empty for summary
            ws.cell(row=row, column=col, value="").border = thin_border
            ws.cell(row=row, column=col).fill = company_summary_fill
            col += 1
            # Company Name for summary
            ws.cell(row=row, column=col, value=f"{company_block['company_name']} - TOTAL").border = thin_border
            ws.cell(row=row, column=col).font = bold
            ws.cell(row=row, column=col).fill = company_summary_fill
            col += 1
            # Designation - leave empty for summary
            ws.cell(row=row, column=col, value="").border = thin_border
            ws.cell(row=row, column=col).fill = company_summary_fill
            col += 1

            # Daily totals for the company
            for daily_total in company_daily_totals:
                val = daily_total if daily_total > 0 else "-"
                cell = ws.cell(row=row, column=col, value=val)
                cell.alignment = center
                cell.border = thin_border
                cell.font = bold
                cell.fill = company_summary_fill
                col += 1

            # Company total meals
            ws.cell(row=row, column=col, value=company_block['company_total_meals']).border = thin_border
            ws.cell(row=row, column=col).font = bold
            ws.cell(row=row, column=col).fill = company_summary_fill
            col += 1
            # Company total amount
            ws.cell(row=row, column=col, value=company_block['company_total_amount']).border = thin_border
            ws.cell(row=row, column=col).font = bold
            ws.cell(row=row, column=col).fill = company_summary_fill
            col += 1
            # Company total employee contribution
            ws.cell(row=row, column=col, value=company_block['company_employee_contribution']).border = thin_border
            ws.cell(row=row, column=col).font = bold
            ws.cell(row=row, column=col).fill = company_summary_fill
            col += 1
            # Company total company contribution
            ws.cell(row=row, column=col, value=company_block['company_company_contribution']).border = thin_border
            ws.cell(row=row, column=col).font = bold
            ws.cell(row=row, column=col).fill = company_summary_fill

            row += 1
        # Add Company Meals Section
        if report_data.get('company_meals'):
            row += 1
            # Company Meals Header
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(headers))
            company_meals_header = ws.cell(row=row, column=1, value="COMPANY MEALS")
            company_meals_header.font = Font(size=12, bold=True)
            company_meals_header.alignment = center
            company_meals_header.fill = PatternFill(start_color="E6B8B7", end_color="E6B8B7",
                                                    fill_type="solid")  # Light red
            row += 1

            # Company Meals Data
            for company_meal in report_data['company_meals']:
                col = 1
                # SL - leave empty for company meals
                ws.cell(row=row, column=col, value="").border = thin_border
                col += 1
                # Company Name
                ws.cell(row=row, column=col, value=company_meal['company_name']).border = thin_border
                col += 1
                # Designation - leave empty
                ws.cell(row=row, column=col, value="").border = thin_border
                col += 1

                # Daily company meals
                for meal_count in company_meal['daily_meals']:
                    val = meal_count if meal_count > 0 else "-"
                    cell = ws.cell(row=row, column=col, value=val)
                    cell.alignment = center
                    cell.border = thin_border
                    cell.fill = company_fill
                    col += 1

                # Company meal totals
                ws.cell(row=row, column=col, value=company_meal['total_meal']).border = thin_border
                ws.cell(row=row, column=col).fill = company_fill
                col += 1
                ws.cell(row=row, column=col, value=company_meal['total_amount']).border = thin_border
                ws.cell(row=row, column=col).fill = company_fill
                col += 1
                # Employee Contribution - leave empty for company meals
                ws.cell(row=row, column=col, value="-").border = thin_border
                ws.cell(row=row, column=col).fill = company_fill
                col += 1
                # Company Contribution
                ws.cell(row=row, column=col, value=company_meal['company_contribution']).border = thin_border
                ws.cell(row=row, column=col).fill = company_fill
                row += 1
        row += 2
        # Summary
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=20)
        sum_title = ws.cell(row=row, column=1, value="Summary")
        sum_title.font = Font(size=12, bold=True)
        sum_title.alignment = Alignment(horizontal="left")
        row += 1

        ws.cell(row=row, column=1, value="Total Employees").font = bold
        ws.cell(row=row, column=2, value=sum(len(c['employees']) for c in report_data['companies']))
        row += 1
        ws.cell(row=row, column=1, value="Total Employee's Meals").font = bold
        ws.cell(row=row, column=2, value=report_data['total_meals'])
        row += 1
        ws.cell(row=row, column=1, value="Total Company Meals").font = bold
        ws.cell(row=row, column=2, value=report_data.get('total_company_meals', 0))
        row += 1
        ws.cell(row=row, column=1, value="Total Amount").font = bold
        ws.cell(row=row, column=2, value=report_data['total_amount'])
        row += 1
        ws.cell(row=row, column=1, value="Total Employee Contribution").font = bold
        ws.cell(row=row, column=2, value=report_data['total_employee_contribution'])
        row += 1
        ws.cell(row=row, column=1, value="Total Company Contribution").font = bold
        ws.cell(row=row, column=2, value=report_data['total_company_contribution'])

        # Save file
        fp = io.BytesIO()
        wb.save(fp)
        file_data = base64.b64encode(fp.getvalue())
        fp.close()

        attachment = self.env['ir.attachment'].create({
            'name': f"Meal_Report_{self.date_from}_{self.date_to}.xlsx",
            'type': 'binary',
            'datas': file_data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f"/web/content/{attachment.id}?download=true",
            'target': 'new',
        }



# this comit for test of new repo push