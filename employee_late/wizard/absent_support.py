from odoo import models, fields, api
from datetime import datetime


class HrAttendanceMassUpdateWizard(models.TransientModel):
    _name = 'hr.attendance.mass.update.wizard'
    _description = 'Mass Update Attendance Status Wizard'

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees'
    )
    target_date = fields.Date(
        string='Target Date',
        default=fields.Date.context_today
    )
    date_from = fields.Date(
        string='From Date'
    )
    date_to = fields.Date(
        string='To Date',
        default=fields.Date.context_today
    )
    update_mode = fields.Selection([
        ('single_date', 'Single Date'),
        ('date_range', 'Date Range')
    ], string='Update Mode', default='single_date', required=True)

    @api.model
    def default_get(self, fields_list):
        res = super(HrAttendanceMassUpdateWizard, self).default_get(fields_list)
        # Pre-select employees from active_ids if available
        if self.env.context.get('active_model') == 'hr.employee' and self.env.context.get('active_ids'):
            res['employee_ids'] = [(6, 0, self.env.context.get('active_ids'))]
        return res

    @api.onchange('update_mode')
    def _onchange_update_mode(self):
        """Reset date fields when mode changes"""
        if self.update_mode == 'single_date':
            self.date_from = False
        else:
            self.target_date = False

    def action_update_attendance(self):
        self.ensure_one()

        # Validate inputs
        if self.update_mode == 'single_date' and not self.target_date:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Validation Error',
                    'message': 'Please select a target date for single date mode.',
                    'type': 'warning',
                    'sticky': False,
                }
            }

        if self.update_mode == 'date_range':
            if not self.date_from or not self.date_to:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': 'Validation Error',
                        'message': 'Please select both From Date and To Date for date range mode.',
                        'type': 'warning',
                        'sticky': False,
                    }
                }
            if self.date_from > self.date_to:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': 'Validation Error',
                        'message': 'From Date cannot be greater than To Date.',
                        'type': 'warning',
                        'sticky': False,
                    }
                }

        # Build domain based on selection
        domain = []

        # Add employee filter if employees are selected
        if self.employee_ids:
            domain.append(('employee_id', 'in', self.employee_ids.ids))

        # Add date filter based on mode
        if self.update_mode == 'single_date':
            start_datetime = datetime.combine(self.target_date, datetime.min.time())
            end_datetime = datetime.combine(self.target_date, datetime.max.time())
            domain.extend([
                ('check_in', '>=', start_datetime),
                ('check_in', '<=', end_datetime),
                ('emp_status', '=', 'absent')
            ])
        else:  # date_range mode
            start_datetime = datetime.combine(self.date_from, datetime.min.time())
            end_datetime = datetime.combine(self.date_to, datetime.max.time())
            domain.extend([
                ('check_in', '>=', start_datetime),
                ('check_in', '<=', end_datetime),
                ('emp_status', '=', 'absent')
            ])

        # Find attendance records
        attendance_records = self.env['hr.attendance'].search(domain)

        if not attendance_records:
            date_display = self.target_date if self.update_mode == 'single_date' else f"{self.date_from} to {self.date_to}"
            employee_display = "selected employees" if self.employee_ids else "all employees"
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'No Records Found',
                    'message': f'No attendance records found for {employee_display} on {date_display}',
                    'type': 'warning',
                    'sticky': False,
                }
            }

        # Update the records using SQL
        record_ids = attendance_records.ids
        if record_ids:
            query = """
                UPDATE hr_attendance 
                SET emp_status = NULL, 
                    comment = NULL, 
                    attendance_status = 'device'
                WHERE id IN %s
            """
            self.env.cr.execute(query, (tuple(record_ids),))

        # Prepare success message
        date_display = self.target_date if self.update_mode == 'single_date' else f"{self.date_from} to {self.date_to}"
        employee_display = "selected employees" if self.employee_ids else "all employees"

        # Return success notification
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Update Successful',
                'message': f'Successfully updated {len(attendance_records)} attendance record(s) for {employee_display} on {date_display}',
                'type': 'success',
                'sticky': False,
            }
        }