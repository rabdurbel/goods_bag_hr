from odoo import fields, models, api
from datetime import datetime


class LateDetailsWizard(models.TransientModel):
    _name = 'late.details.wizard'
    _description = "Late Details Wizard"

    employee = fields.Many2one('hr.employee', string="Employee", required=True,
                               )
    # default = lambda self: self.env.user.employee_ids and self.env.user.employee_ids[0].id or False,
    company = fields.Many2one('res.company', string="Company", required=True)
    late_dates = fields.Text(string="Dates")
    late_time = fields.Text(string="Late Times")
    late_reason = fields.Text(string="Reason", required=True)
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    month_name = fields.Char(string="Month Name")
    total_late = fields.Integer(string="Total Late")
    total_present = fields.Integer(string="Total Present")
    available_lieu_dates = fields.Text(string="Available Lieu")
    adjust_lieu_date = fields.Text(string="Adjust Lieu Dates")
    approve_mode = fields.Selection(
        [('approval', 'General Approval'), ('casual', 'Adjust CL'), ('lieu', 'Adjust Lieu'), ('relax', 'Relax Approval')], required=True,
        string="Approval Mode")
    late_dates_for_approve = fields.Text(string="Late Dates For Approve", required=True)
    late_times_for_approve = fields.Text(string="Late Times For Approve", required=True)

    # @api.onchange('company')
    # def _onchange_company(self):
    #     """Update domain for employee field based on selected company."""
    #     if self.company:
    #         domain = [('company_id', '=', self.company.id)]
    #         # Limit employee selection to the logged-in user's employee
    #         if self.env.user.employee_ids:
    #             domain.append(('id', 'in', self.env.user.employee_ids.ids))
    #         return {'domain': {'employee': domain}}
    #     else:
    #         return {'domain': {'employee': []}}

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
            lates_times = []
            for rec in attendance:
                if rec.late_check_in > 0 and rec.late_approve == False and rec.late_adjusted == False:
                    late_dates.append(rec.check_in.strftime('%d-%m-%Y'))
                    lates_times.append(rec.check_in.strftime('%d-%m-%Y %H:%M'))
                    self.total_late += 1
            self.late_dates = ',  '.join(late_dates)
            self.late_time = ',  '.join(lates_times)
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

    def apply_for_late_approval(self):
        # Search for existing late details for the employee within the date range
        existing_record = self.env['late.details'].search([
            ('employee', '=', self.employee.id),
            ('date_from', '=', self.date_from),
            ('date_to', '=', self.date_to),
            ('approve_mode', '=', self.approve_mode)
        ], limit=1)
        values = {
            'employee': self.employee.id,
            'company': self.company.id,
            'late_dates': self.late_dates_for_approve,
            'late_time': self.late_times_for_approve,
            'late_reason': self.late_reason,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'approve_mode': self.approve_mode,
            'adjust_lieu_date': self.adjust_lieu_date,
            'late_approve': False,
            'state': 'draft'  # Initial state can be set as 'draft'
        }
        if existing_record:
            # Update the existing record
            existing_record.write(values)
        else:
            # Create a new record
            self.env['late.details'].create(values)

        return {
            'type': 'ir.actions.act_window',
            'name': 'Late Details',
            'view_mode': 'tree,form',
            'res_model': 'late.details',
            'domain': [('employee', '=', self.employee.id)],
            'context': {'default_employee': self.employee.id}
        }
