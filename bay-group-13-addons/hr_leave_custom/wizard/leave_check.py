from odoo import models, fields, api


class LeaveCheck(models.TransientModel):
    _name = 'leave.check'
    _description = "Leave Check"

    employee = fields.Many2one('hr.employee', string="Employee", required=True)
    leave_check_line_ids = fields.One2many('leave.check.line', 'leave_check_line_id', string="line ids")

    @api.onchange('employee')
    def _onchange_employee(self):
        if self.employee:
            active_company_id = self.employee.company_id.id
            domain = {'domain': {'employee': [('company_id', '=', active_company_id)]}}
        else:
            domain = {'domain': {'employee': []}}
        return domain

    @api.onchange('employee')
    def onchange_employee(self):
        if self.employee:
            self.leave_check_line_ids.unlink()
            leave_check_lines = []
            # Calculate the start and end date of the current year
            current_year_start = fields.Date.today().replace(month=1, day=1)
            current_year_end = fields.Date.today().replace(month=12, day=31)
            # search current year lieu leave available
            lieu_avialable = self.env['hr.attendance'].search_count([
                ('employee_id', '=', self.employee.id),
                ('check_in', '>=', current_year_start),
                ('check_out', '<=', current_year_end),
                ('emp_status', '=', 'lieu'),
                # ('lieu_adjusted', '=', False),
            ])
            lieu_hours = lieu_avialable * 9
            print("lieu_avialable ", lieu_avialable)
            # Search for leave allocations for the selected employee in the current year
            leave_allocations = self.env['hr.leave.allocation'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('validate_from', '>=', current_year_start),
                ('validate_to', '<=', current_year_end),
            ])
            sick_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', current_year_start),
                ('date_to', '<=', current_year_end),
                ('holiday_status_id.name', 'in', ['Sick Leave']),
            ])
            casual_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', current_year_start),
                ('date_to', '<=', current_year_end),
                ('holiday_status_id.name', 'in', ['Casual Leave']),
            ])
            lieu_leave_records = self.env['hr.leave'].search([
                ('employee_id', '=', self.employee.id),
                ('state', '=', 'validate'),
                ('date_from', '>=', current_year_start),
                ('date_to', '<=', current_year_end),
                ('holiday_status_id.name', 'in', ['Lieu Leave']),
            ])
            print("lieu_leave_records ", lieu_leave_records)
            # Sum up the number_of_days from leave records
            total_sick_leave_hour = sum(leave.number_of_hours_display for leave in sick_leave_records)
            total_casual_leave_hour = sum(leave.number_of_hours_display for leave in casual_leave_records)
            total_lieu_leave_hour = sum(leave.number_of_hours_display for leave in lieu_leave_records)
            print("total_lieu_leave_hour", total_lieu_leave_hour)
            for allocation in leave_allocations:
                # Get the holiday_status_id and number_of_hours_display from leave allocation
                holiday_status_id = allocation.holiday_status_id
                number_of_hours_display = allocation.number_of_hours_display
                # entertained_hours = total_sick_leave_hour if holiday_status_id.name == 'Sick Leave' else total_casual_leave_hour
                if holiday_status_id.name == 'Sick Leave':
                    entertained_hours = total_sick_leave_hour
                elif holiday_status_id.name == 'Casual Leave':
                    entertained_hours = total_casual_leave_hour
                balance_hours = number_of_hours_display - entertained_hours
                # Create a LeaveCheckLine record with the retrieved details
                leave_check_line = self.env['leave.check.line'].new({
                    'leave_name': holiday_status_id.name,
                    'allocated_amount': number_of_hours_display,
                    'entertained': entertained_hours,
                    'balance': balance_hours,
                })
                leave_check_lines.append((0, 0, leave_check_line._convert_to_write(leave_check_line._cache)))
            leave_check_lines.append((0, 0, {
                'leave_name': 'Lieu Leave',
                'allocated_amount': lieu_hours,  # No allocation for Lieu Leave
                'entertained': total_lieu_leave_hour,
                'balance': lieu_hours - total_lieu_leave_hour,  # Calculate balance as needed
            }))
            self.leave_check_line_ids = leave_check_lines


class LeaveCheckLine(models.TransientModel):
    _name = 'leave.check.line'
    _description = "leave check line"

    leave_name = fields.Char(string="Leave")
    allocated_amount = fields.Float(string="Allocated Hours")
    entertained = fields.Float(string="Entertained Hours")
    balance = fields.Float(string="Balance Hours")
    leave_check_line_id = fields.Many2one('leave.check', string="line id")

