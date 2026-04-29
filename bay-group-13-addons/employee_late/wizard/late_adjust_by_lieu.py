from odoo import fields, models, api
from datetime import datetime
from datetime import timedelta
from odoo.exceptions import ValidationError


class LateAdjustByLieu(models.TransientModel):
    _name = 'late.adjust.lieu'
    _description = "Late adjust by lieu, 3 late will be deduct one lieu"

    employee = fields.Many2one('hr.employee', string="Employee", required=True)
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    month_name = fields.Char("Month Name", readonly=True)
    total_late = fields.Integer(string="Total Late", readonly=True)
    total_present = fields.Integer(string="Total Present", readonly=True)

    late_dates = fields.Text(string="Late Dates", readonly=True)
    available_lieu_dates = fields.Text(string="Available Lieu", readonly=True)

    adjust_late_date = fields.Text(string="Adjust Late Dates", required=True)
    adjust_lieu_date = fields.Text(string="Adjust Lieu Dates", required=True)

    @api.onchange('employee')
    def _onchange_employee(self):
        if self.employee:
            active_company_id = self.employee.company_id.id
            domain = {'domain': {'employee': [('company_id', '=', active_company_id)]}}
        else:
            domain = {'domain': {'employee': []}}
        return domain

    @api.onchange('employee')
    def onchange_attendance_count(self):
        if self.employee:
            # formatted date
            fmt = '%Y-%m-%d'
            date_from = datetime.strptime(str(self.date_from), fmt)
            date_to = datetime.strptime(str(self.date_to), fmt)
            # between these two date calculate number of month name
            month_list = [datetime.strptime('%2.2d-%2.2d' % (year, month), '%Y-%m').strftime('%b-%Y')
                          for year in range(date_from.year, date_to.year + 1)
                          for month in range(date_from.month if year == date_to.year else 1,
                                             date_to.month + 1 if year == date_to.year else 13)]
            self.month_name = month_list
            # calculate attendance and late of an employee
            attendance = self.env['hr.attendance'].search(
                [('employee_id', '=', self.employee.id),
                 ('check_in', '>=', self.date_from),
                 ('check_in', '<=', self.date_to)])
            self.total_present = len(attendance)
            late_dates = []
            for rec in attendance:
                if rec.late_check_in > 0 and rec.late_approve == False and rec.late_adjusted == False:
                    late_dates.append(rec.check_in.strftime('%d-%m-%Y'))
                    self.total_late += 1
            self.late_dates = ',  '.join(late_dates)
            current_year = datetime.now().year
            lieues = self.env['hr.attendance'].search([('employee_id', '=', self.employee.id),
                                                       ('emp_status', '=', 'lieu'),
                                                       ('lieu_adjusted', '=', False),
                                                       ('check_in', '>=', f'{current_year}-01-01 00:00:00'),
                                                       ('check_in', '<=', f'{current_year}-12-31 23:59:59'),
                                                       ])
            lieu_dates = []
            for lieu in lieues:
                lieu_dates.append(lieu.check_in.strftime('%d-%m-%Y'))
            self.available_lieu_dates = ', '.join(lieu_dates)

    def late_adjust_by_lieu(self):
        # Step 1: Parse the values of adjust_late_date and adjust_lieu_date
        if isinstance(self.adjust_late_date, str):
            adjust_late_dates = [date.strip() for date in self.adjust_late_date.split(',') if date.strip()]
        else:
            adjust_late_dates = []

        if isinstance(self.adjust_lieu_date, str):
            adjust_lieu_dates = [date.strip() for date in self.adjust_lieu_date.split(',') if date.strip()]
        else:
            adjust_lieu_dates = []
        # Step 2: Search for corresponding hr.attendance records based on the parsed dates and employee ID
        late_attendance_records = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', min([datetime.strptime(date, '%d-%m-%Y') for date in adjust_late_dates])),
            ('check_in', '<=',
             max([datetime.strptime(date, '%d-%m-%Y') + timedelta(days=1) for date in adjust_late_dates])),
        ])
        lieu_attendance_records = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', min([datetime.strptime(date, '%d-%m-%Y') for date in adjust_lieu_dates])),
            ('check_in', '<=',
             max([datetime.strptime(date, '%d-%m-%Y') + timedelta(days=1) for date in adjust_lieu_dates])),
        ])
        # Step 3: Update the late_adjust and lieu_adjust fields for the found records
        if len(late_attendance_records) >= 3 and len(lieu_attendance_records) == 1 or (
                len(late_attendance_records) >= 6 and len(lieu_attendance_records) == 2) or (
                len(late_attendance_records) >= 9 and len(lieu_attendance_records) == 3):
            for record in late_attendance_records:
                cleaned_dates = [date.strip("[]'") for date in adjust_lieu_dates]
                new_comment = f'Late adjusted by {", ".join(cleaned_dates)}'
                existing_comment = record.comment or ''
                comment = f"{existing_comment}\n{new_comment}"
                record.write({'late_adjusted': True, 'comment': comment})
            for record in lieu_attendance_records:
                new_comment = f'Lieu adjusted by {", ".join(adjust_late_dates)}'
                existing_comment = record.comment or ''
                comment = f"{existing_comment}\n{new_comment}"
                record.write({'lieu_adjusted': True, 'comment': comment})
            message = 'Late and Lieu updated successfully!'
        else:
            message = 'Invalid counts. Please check the number of late and lieu records.'
        # Show a popup message
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': message,
                'sticky': False,
            },
        }
