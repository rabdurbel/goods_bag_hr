from odoo import models, fields, api, tools, _
from datetime import datetime, timedelta
from odoo.exceptions import ValidationError


class LieuAttendanceRequest(models.Model):
    _name = 'lieu.attendance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "lieu attendance request"
    _rec_name = "employee"

    employee = fields.Many2one('hr.employee', string="Employee", tracking=True, required=True)
    lieu_datetime_from = fields.Datetime(string="From", tracking=True, required=True,)
    lieu_datetime_to = fields.Datetime(string="To", tracking=True, required=True,)
    reason = fields.Text(string="Reason", tracking=True, required=True,)
    company = fields.Many2one('res.company', compute='_compute_company', store=True,  string="Company")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'),
                              ('validate1', 'Department'),
                              ('hr', 'HR'),
                              ('unit', 'Unit'),
                              ('management', 'Management'),
                              ('done', 'Done'),
                              ], default="draft",
                             string="State", tracking=True)

    @api.depends('employee')
    def _compute_company(self):
        for record in self:
            record.company = record.employee.company_id.id if record.employee else False


    # def confirm_employee(self):
    #     for rec in self:
    #         rec.state = 'validate1'
    #
    # def confirm_department(self):
    #     for rec in self:
    #         rec.state = 'hr'
    #
    # def confirm_hr(self):
    #     for rec in self:
    #         rec.state = 'unit'
    #
    # def confirm_unit(self):
    #     for rec in self:
    #         rec.state = 'management'

    # def confirm_management(self):
    #     for rec in self:
    #         rec.state = 'done'

    def approve_request(self):
        """Main approval method following the same pattern as leave approval"""
        for rec in self:
            if rec.state == 'done':
                raise ValidationError(_("This request is already fully approved."))
            # Check if there are any approver lines assigned to the employee
            if not rec.employee.approver_line_ids:
                raise ValidationError(_("No approvers assigned to the employee."))

            # Get current user's employee record
            user = self.env.user
            emp_id = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
            if not emp_id:
                raise ValidationError(_("Your employee record is not linked to your user account."))
            # Find matching approver line
            matching_approver_line = rec.employee.approver_line_ids.filtered(
                lambda line: line.employee_approver.id == emp_id.id)

            # Check if there is a matching approver line
            if not matching_approver_line:
                raise ValidationError(_("You are not assigned as an approver for this request."))
            current_state = rec.state
            next_state = None
            # Approval logic
            # if (current_state == 'confirm' or current_state == 'draft') and (matching_approver_line.state == 'confirm' or matching_approver_line.state == 'hr' or matching_approver_line.state == 'validate1'):
            #     next_state = 'validate1'
            # elif current_state == 'validate1' and matching_approver_line.state == 'validate1':
            #     next_state = 'hr'
            # elif current_state == 'hr' and matching_approver_line.state == 'hr':
            #     next_state = 'unit'
            # elif current_state == 'unit' and (matching_approver_line.state == 'validate' or matching_approver_line.state == 'unit'):
            #     next_state = 'done'
            # elif current_state == 'management':
            #     next_state = 'done'
            # else:
            #     raise ValidationError(_("You are not authorized to approve this request at this stage."))
            # # Update state
            # rec.state = next_state
            # # Final step: generate attendance
            # if next_state == 'done':
            #     rec.lieu_attendance_generate()
            # # Post a message
            # rec.message_post(body=_("State changed to %s by approver %s.") % (next_state, emp_id.name))
            # Check all approver lines to find the highest possible state transition
            for approver_line in matching_approver_line:
                # Approval logic
                if (current_state in ['confirm', 'draft']) and (approver_line.state in ['confirm', 'hr', 'validate1', 'unit', 'validate']):
                    next_state = 'validate1'
                elif current_state == 'validate1' and (approver_line.state in ['hr', 'validate1', 'unit', 'validate']):
                    next_state = 'hr'
                elif current_state == 'hr' and (approver_line.state in ['hr', 'unit', 'validate']):
                    next_state = 'unit'
                elif current_state == 'unit' and approver_line.state in ['validate', 'unit']:
                    next_state = 'done'
                elif current_state == 'management':
                    next_state = 'done'
                # If we found a valid transition, break the loop
                if next_state:
                    break
            if not next_state:
                raise ValidationError(_("You are not authorized to approve this request at this stage."))
            # Update state
            rec.state = next_state
            # Final step: generate attendance
            if next_state == 'done':
                rec.lieu_attendance_generate()
            # Post a message
            rec.message_post(body=_("State changed to %s by approver %s.") % (next_state, emp_id.name))
        return True


    @api.model
    def create_attendance_record(self, check_in, check_out, reason):
        # Create attendance record
        return self.env['hr.attendance'].create({
            'employee_id': self.employee.id,
            'custom_check_in': check_in,
            'custom_check_out': check_out,
            'emp_status': 'lieu',
            'comment': reason,
        })

    def lieu_attendance_generate(self):
        lieu_date_from = fields.Datetime.to_datetime(self.lieu_datetime_from).date()
        lieu_date_to = fields.Datetime.to_datetime(self.lieu_datetime_to).date()
        time_difference = self.lieu_datetime_to - self.lieu_datetime_from
        if time_difference < timedelta(hours=6):
            raise Warning(_("The time difference should be greater than 6 hours."))

        # Search for attendance record for the given employee and date
        attendance_record = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', lieu_date_from),
            ('check_out', '<=', lieu_date_to),
        ], limit=1)
        print("attendance_record :", attendance_record)
        if attendance_record:
            # Update the emp_status field in the lieu.attendance record
            attendance_record.write({'emp_status': 'lieu', 'comment': self.reason})
            message = _('Attendance record updated.')
        else:
            # Create attendance record if not found
            self.create_attendance_record(self.lieu_datetime_from, self.lieu_datetime_to, self.reason)
            message = _('New attendance record created.')
        # Update the state of lieu.attendance record
        self.write({'state': 'done'})
        current_user = self.env.user
        if message:
            # Show a web notification with the message if it's not empty
            self.env['bus.bus'].sendone(
                (self._cr.dbname, 'res.partner', current_user.partner_id.id),
                {'type': 'simple_notification', 'title': _('Success'), 'message': message}
            )
        return True

    def lieu_attendance_cancel(self):
        attendance_record = self.env['hr.attendance'].search([
            ('employee_id', '=', self.employee.id),
            ('check_in', '>=', self.lieu_datetime_from),
            ('check_out', '<=', self.lieu_datetime_to),
        ], limit=1)
        print("attendance_record ", attendance_record)
        print("attendance_record :", attendance_record)
        if attendance_record and attendance_record.check_in:
            # Update the emp_status field in the lieu.attendance record
            attendance_record.write({'emp_status': False, 'comment': ''})
            self.write({'state': 'draft'})
            return True
        else:
            return False
