from odoo import fields, models, api
import json
from datetime import datetime


class IndividualLeaveReports(models.TransientModel):
    _name = "individual.leave.report.wizard"
    _description = "Individual Leave Reports Wizard"

    employee_id = fields.Many2one('hr.employee', string="Employee")

    def individual_leave_report_generate(self):
        weekend_days = []
        if self.employee_id.contract_id.friday:
            weekend_days.append(self.employee_id.contract_id.friday)
        if self.employee_id.contract_id.saturday:
            weekend_days.append(self.employee_id.contract_id.saturday)

        # Now weekend_days contains the configured weekend days for the employee
        weekend_days = [str(day) for day in weekend_days]
        weekday = ",".join(weekend_days)
        print("Weekday:", weekday)
        current_year = datetime.now().year
        print("current_year :", current_year)
        domain = [
            ('employee_id', '=', self.employee_id.id),
        ]
        # if self.employee_id:
        #     domain.append(('employee_id.staff_worker', '=', self.employee_type))
        leave_allocation = self.env['hr.leave.allocation'].search(domain)
        print("leave_allocation", leave_allocation)
        start_of_year_str = f'{current_year}-01-01 00:00:00'
        end_of_year_str = f'{current_year}-12-31 23:59:59'
        start_of_year = datetime.strptime(start_of_year_str, '%Y-%m-%d %H:%M:%S')
        end_of_year = datetime.strptime(end_of_year_str, '%Y-%m-%d %H:%M:%S')
        compensatory_leave = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee_id.id),
            ('emp_status', '=', 'lieu'),
            ('lieu_adjusted', '=', False),
            ('check_in', '>=', start_of_year.strftime('%Y-%m-%d %H:%M:%S')),
            ('check_in', '<=', end_of_year.strftime('%Y-%m-%d %H:%M:%S')),
        ])
        print("compensatory_leave ", compensatory_leave)
        attendance = self.env['hr.attendance'].search([('employee_id', '=', self.employee_id.id),
                                                       ('check_in', 'not ilike', weekday)
                                                       ])
        # without weekend
        attendance_count = [record for record in attendance if record.check_in.strftime('%A').lower() != weekday]
        print("attendance_count without weekend", len(attendance_count))
        earn_leave = round(len(attendance_count) / 18)
        sick_leave = 0
        casual_leave = 0
        maternity_leave = 0
        for allocation in leave_allocation:
            if allocation.holiday_status_id.name == 'Sick Leave':
                sick_leave += allocation.number_of_days_display
            if allocation.holiday_status_id.name == 'Casual Leave':
                casual_leave += allocation.number_of_days_display
            if allocation.holiday_status_id.name == 'Maternity Leave':
                maternity_leave += allocation.number_of_days_display
        leave_taken_domain = [
            ('employee_id', '=', self.employee_id.id),
            ('state', '=', 'validate'),
            ('request_date_from', '>=', f'{current_year}-01-01'),
            ('request_date_to', '<', f'{current_year + 1}-01-01'),
        ]
        leave_taken = self.env['hr.leave'].search(leave_taken_domain)
        sick_leave_taken = 0
        casual_leave_taken = 0
        compensatory_leave_taken = 0
        maternity_leave_taken = 0
        earn_leave_taken = 0
        for leave in leave_taken:
            if leave.holiday_status_id.name == 'Sick Leave':
                sick_leave_taken += leave.number_of_days
            if leave.holiday_status_id.name == 'Casual Leave':
                casual_leave_taken += leave.number_of_days
            if leave.holiday_status_id.name == 'Compensatory Leave':
                compensatory_leave_taken += leave.number_of_days
            if leave.holiday_status_id.name == 'Maternity Leave':
                maternity_leave_taken += leave.number_of_days
            if leave.holiday_status_id.name == 'Earn Leave':
                earn_leave_taken += leave.number_of_days
        # leave balance
        sick_leave_balance = sick_leave - sick_leave_taken
        casual_leave_balance = casual_leave - casual_leave_taken
        compensatory_leave_balance = len(compensatory_leave) - compensatory_leave_taken
        maternity_leave_balance = maternity_leave - maternity_leave_taken
        earn_leave_balance = earn_leave - earn_leave_taken
        report_data = {
            'name': self.employee_id.name,
            'department': self.employee_id.department_id.name,
            'designation': self.employee_id.job_id.name,
            'sick_leave': sick_leave,
            'casual_leave': casual_leave,
            'compensatory_leave': len(compensatory_leave),
            'maternity_leave': maternity_leave,
            'earn_leave': earn_leave,
            'sick_leave_taken': sick_leave_taken,
            'casual_leave_taken': casual_leave_taken,
            'compensatory_leave_taken': compensatory_leave_taken,
            'maternity_leave_taken': maternity_leave_taken,
            'earn_leave_taken': earn_leave_taken,
            'sick_leave_balance': sick_leave_balance,
            'casual_leave_balance': casual_leave_balance,
            'compensatory_leave_balance': compensatory_leave_balance,
            'maternity_leave_balance': maternity_leave_balance,
            'earn_leave_balance': earn_leave_balance,
        }
        print(report_data)
        return self.env.ref('corporate_hr_reports.action_individual_leave_generate_report').report_action(self, data={'report_data': report_data})



