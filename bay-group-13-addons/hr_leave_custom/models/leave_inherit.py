from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from datetime import timedelta


class LeaveInherit(models.Model):
    _inherit = 'hr.leave'

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('validate1', 'Department'),
        ('hr', 'HR'),
        ('unit', 'Unit'),
        ('management', 'Management'),
        ('validate', 'Validated'),
        ('refuse', 'Refused'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, tracking=True, default='draft')
    leave_policy = fields.Text(string="Policy", store=True)

    @api.onchange('holiday_status_id')
    def onchange_policy(self):
        if self.holiday_status_id:
            policy = self.env['leave.policy'].search([('leave_name.name', '=', self.holiday_status_id.name)], limit=1)
            if policy:
                self.leave_policy = policy.policy
            else:
                self.leave_policy = None
        else:
            self.leave_policy = None

    @api.model
    def create(self, vals):
        # leave_type = vals.get('holiday_status_id') or self.env.context.get('default_holiday_status_id')
        leave_type = self.holiday_status_id
        if leave_type and leave_type.name == 'Sick Leave' and vals.get('number_of_days', 0.0) > 2 and not self._check_attachments(vals):
            raise ValidationError(_("You must attach documents when Sick Leave exceeds 2 days."))
        return super(LeaveInherit, self).create(vals)

    def write(self, vals):
        if 'number_of_days' in vals and vals['number_of_days'] > 2 and not self._check_attachments():
            leave_type = self.holiday_status_id
            if leave_type and leave_type.name == 'Sick Leave':
                raise ValidationError(_("You must attach documents when Sick Leave exceeds 2 days."))
        return super(LeaveInherit, self).write(vals)

    def _check_attachments(self, vals=None):
        if vals and 'attachment_ids' in vals:
            # Check attachments from vals during create or update
            attachment_ids = vals.get('attachment_ids')
            if attachment_ids:
                return True
            else:
                return False
        else:
            # Check existing attachments
            if self.env['ir.attachment'].search_count([('res_model', '=', 'hr.leave'), ('res_id', '=', self.id)]) > 0:
                return True
            else:
                return False

    def approve_leave_state(self):
        for rec in self:
            # Check if the leave is Sick Leave and if attachments are required
            if rec.holiday_status_id.name == 'Sick Leave' and rec.number_of_days > 2 and not rec._check_attachments():
                raise ValidationError(_("You must attach documents when Sick Leave exceeds 2 days."))
            # Check if there is any approver line assigned to the employee
            if not rec.employee_id.approver_line_ids:
                raise ValidationError("No approver assigned to the employee.")
            # Find the appropriate approver line where employee_approver matches the current user's employee_id
            user = self.env.user
            emp_id = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
            # user_employee_id = self.env.user.employee_id.id
            matching_approver_line = rec.employee_id.approver_line_ids.filtered(
                lambda line: line.employee_approver.id == emp_id.id)
            # Check if there is a matching approver line
            if matching_approver_line:
                # Check if the matching approver line's state is one of the valid states
                valid_states = ['confirm', 'validate1', 'hr', 'unit', 'management', 'validate', 'refuse']
                if matching_approver_line.state in valid_states:
                    # Update the state of the leave request
                    rec.state = matching_approver_line.state
                    check_in_updated = False
                    check_out_updated = False
                    if matching_approver_line.state == 'validate':
                        request_datetime = fields.Datetime.from_string(rec.request_date_from)
                        request_datetime += timedelta(hours=float(rec.request_hour_from))
                        print("request_datetime ", request_datetime)
                        request_datetime_to = fields.Datetime.from_string(rec.request_date_from)
                        request_datetime_to += timedelta(hours=float(rec.request_hour_to))

                        request_date_only = request_datetime.date()
                        attendance_record = self.env['hr.attendance'].search([
                            ('employee_id', '=', rec.employee_id.id),
                            ('check_in', '>=', request_date_only),
                            ('check_in', '<=', request_date_only)
                        ], limit=1)
                        # Update attendance record if necessary
                        message_parts = [f"State has changed to {rec.state}."]
                        if attendance_record:
                            try:
                                # Update check_in if it is later than request_datetime_from
                                if rec.request_unit_hours and attendance_record.check_in > request_datetime:
                                    attendance_record.write({
                                        'check_in': request_datetime,
                                        'custom_check_in': request_datetime - timedelta(hours=6)
                                    })
                                    check_in_updated = True
                                # Update check_out if it is earlier than request_datetime_to
                                if rec.request_unit_hours and attendance_record.check_out < request_datetime_to:
                                    attendance_record.write({
                                        'check_out': request_datetime_to,
                                        'custom_check_out': request_datetime_to - timedelta(hours=6)
                                    })
                                    check_out_updated = True
                            except Exception as e:
                                print(f"Error updating attendance record: {e}")
                    message = _("State has changed to %s") % rec.state
                    if check_in_updated or check_out_updated:
                        message += _(", and attendance times have been updated.")
                    self.env['bus.bus'].sendone(
                        (self._cr.dbname, 'res.partner', self.env.user.partner_id.id),
                        {'type': 'simple_notification', 'title': _('State Change'),
                         'message': message,
                         'effect': {
                             'fadeout': 'slow',
                             'message': 'Responsible Leave updated successfully.',
                             'type': 'rainbow_man',
                         }
                         }
                    )
                    return True  # Exit the loop and method if state is updated successfully
                else:
                    raise ValidationError("You are not authorized to approve this leave request.")
            else:
                raise ValidationError("You are not assigned as an approver for this leave request.")

    def _check_approval_update(self, state):
        """ Override to disable approval update validation. """
        pass

    @api.constrains('date_from', 'date_to', 'state', 'employee_id')
    def _check_date(self):
        for holiday in self.filtered('employee_id'):
            # Create the domain for overlapping leaves
            domains = [
                ('date_from', '<', holiday.date_to),
                ('date_to', '>', holiday.date_from),
                ('employee_id', '=', holiday.employee_id.id),
                ('id', '!=', holiday.id),
                ('state', 'not in', ['cancel', 'validate'])
            ]
            overlapping_leaves = self.search(domains)
            if overlapping_leaves:
                raise ValidationError(_('You cannot set 2 times off that overlap on the same day for the same employee.'))


class HrEmployeeBaseInherit(models.AbstractModel):
    _inherit = "hr.employee.base"

    current_leave_state = fields.Selection(
        compute='_compute_leave_status', string="Current Time Off Status",
        selection=[
            ('draft', 'To Submit'),
            ('confirm', 'To Approve'),
            ('validate1', 'Department'),
            ('hr', 'HR'),
            ('unit', 'Unit'),
            ('management', 'Management'),
            ('validate', 'Validated'),
            ('refuse', 'Refused'),
            ('cancel', 'Cancelled')
        ])



class PublicLeave(models.Model):
    _inherit = 'resource.calendar.leaves'

    leave_type = fields.Selection([('public', 'Festival Holiday'), ('executive', 'Executive Order Leave')], string="Leave Type", default='public')
