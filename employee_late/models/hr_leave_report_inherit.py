from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, datetime


class HrLeaveInherit(models.Model):
    _inherit = 'hr.leave'

    request_date_from = fields.Date()
    request_date_to = fields.Date()
    #
    # @api.constrains('request_date_from', 'request_date_to', 'holiday_status_id')
    # def _check_leave_dates(self):
    #     """Validate leave dates based on attachment presence for Short Leave only"""
    #     for leave in self:
    #         # Check if this is Short Leave
    #         is_short_leave = leave.holiday_status_id and leave.holiday_status_id.name == 'Short Leave'
    #
    #         # Only apply validation for Short Leave
    #         if is_short_leave:
    #             # Check if we have request dates
    #             if leave.request_date_from and leave.request_date_to:
    #                 today = date.today()
    #
    #                 # Check if there's an attachment (using your custom field)
    #                 has_attachment = bool(leave.leave_attachment)
    #
    #                 # For leaves without attachment: only allow current or previous dates
    #                 if not has_attachment:
    #                     if leave.request_date_from <= today:
    #                         raise ValidationError(_(
    #                             "You can only apply for Short Leave from current or previous dates "
    #                             "when no attachment is provided. Please add an attachment to "
    #                             "apply for previous dates."
    #                         ))
    #                     if leave.request_date_to <= today:
    #                         raise ValidationError(_(
    #                             "You can only apply for Short Leave until current or previous dates "
    #                             "when no attachment is provided. Please add an attachment to "
    #                             "apply for previous dates."
    #                         ))
    #
    #                 # Validate that from date is not greater than to date
    #                 if leave.request_date_from > leave.request_date_to:
    #                     raise ValidationError(_(
    #                         "Request start date cannot be later than request end date."
    #                     ))
    #
    # @api.constrains('date_from', 'date_to', 'holiday_status_id')
    # def _check_leave_dates_based_on_attachment(self):
    #     """Validate main leave dates based on attachment presence for Short Leave only"""
    #     for leave in self:
    #         # Check if this is Short Leave
    #         is_short_leave = leave.holiday_status_id and leave.holiday_status_id.name == 'Short Leave'
    #
    #         # Only apply validation for Short Leave
    #         if is_short_leave:
    #             today = date.today()
    #             # Check if there's an attachment (using your custom field)
    #             has_attachment = bool(leave.leave_attachment)
    #
    #             # For leaves without attachment: prevent previous dates
    #             if not has_attachment:
    #                 # Convert datetime to date for comparison
    #                 if leave.date_from:
    #                     date_from = leave.date_from
    #                     # If it's datetime, convert to date
    #                     if isinstance(date_from, datetime):
    #                         date_from = date_from.date()
    #                     if date_from <= today:
    #                         raise ValidationError(_(
    #                             "You cannot create Short Leave for previous or today dates (%s) without an attachment. "
    #                             "Please add an attachment to proceed." % date_from
    #                         ))
    #
    #                 if leave.date_to:
    #                     date_to = leave.date_to
    #                     # If it's datetime, convert to date
    #                     if isinstance(date_to, datetime):
    #                         date_to = date_to.date()
    #                     if date_to <= today:
    #                         raise ValidationError(_(
    #                             "You cannot create Short Leave for previous or today dates (%s) without an attachment. "
    #                             "Please add an attachment to proceed." % date_to
    #                         ))
    #
    # @api.onchange('leave_attachment', 'holiday_status_id')
    # def _onchange_attachment_or_leave_type(self):
    #     """Clear validation errors when attachment is added or leave type changes"""
    #     if self.holiday_status_id and self.holiday_status_id.name == 'Short Leave':
    #         if self.leave_attachment:
    #             # If attachment is added for Short Leave, allow previous dates
    #             # Just refresh the fields to clear any warnings
    #             self.date_from = self.date_from
    #             self.date_to = self.date_to
    #
    # @api.model
    # def create(self, vals):
    #     """Override create to validate before record creation"""
    #     self._validate_short_leave_dates(vals)
    #     return super(HrLeaveInherit, self).create(vals)
    #
    # # def write(self, vals):
    # #     """Override write to validate before updating"""
    # #     for record in self:
    # #         # Combine existing values with new values for validation
    # #         update_vals = vals.copy()
    # #         record._validate_short_leave_dates(update_vals)
    # #     return super(HrLeaveInherit, self).write(vals)
    #
    # def _validate_short_leave_dates(self, vals):
    #     """Helper method to validate Short Leave dates based on attachment"""
    #     today = date.today()
    #
    #     # Check if this is Short Leave
    #     is_short_leave = False
    #
    #     # Get holiday status from vals or existing record
    #     if 'holiday_status_id' in vals:
    #         holiday_id = vals.get('holiday_status_id')
    #         if holiday_id:
    #             # Handle both ID and command formats
    #             if isinstance(holiday_id, (int,)):
    #                 holiday = self.env['hr.leave.type'].browse(holiday_id)
    #                 is_short_leave = holiday.name == 'Short Leave'
    #             elif isinstance(holiday_id, (list, tuple)) and len(holiday_id) > 0:
    #                 # For many2many commands like [(6, 0, [id])]
    #                 if holiday_id[0] == 6 and len(holiday_id) > 2:
    #                     holiday_ids = holiday_id[2]
    #                     if holiday_ids:
    #                         holiday = self.env['hr.leave.type'].browse(holiday_ids[0])
    #                         is_short_leave = holiday.name == 'Short Leave'
    #     elif self.holiday_status_id:
    #         is_short_leave = self.holiday_status_id.name == 'Short Leave'
    #
    #     # Only validate if it's Short Leave
    #     if is_short_leave:
    #         # Get attachment status (using your custom field)
    #         has_attachment = False
    #         if 'leave_attachment' in vals:
    #             # If attachment is being added in this operation
    #             has_attachment = bool(vals.get('leave_attachment'))
    #         elif self.leave_attachment:
    #             has_attachment = bool(self.leave_attachment)
    #
    #         # Get dates from vals or existing record
    #         date_from = vals.get('date_from') or (self.date_from if hasattr(self, 'date_from') else None)
    #         date_to = vals.get('date_to') or (self.date_to if hasattr(self, 'date_to') else None)
    #         req_date_from = vals.get('request_date_from') or (
    #             self.request_date_from if hasattr(self, 'request_date_from') else None)
    #         req_date_to = vals.get('request_date_to') or (
    #             self.request_date_to if hasattr(self, 'request_date_to') else None)
    #
    #         # Convert to date objects if they are strings or datetime
    #         if date_from:
    #             if isinstance(date_from, str):
    #                 date_from = fields.Date.from_string(date_from)
    #             elif isinstance(date_from, datetime):
    #                 date_from = date_from.date()
    #
    #         if date_to:
    #             if isinstance(date_to, str):
    #                 date_to = fields.Date.from_string(date_to)
    #             elif isinstance(date_to, datetime):
    #                 date_to = date_to.date()
    #
    #         if req_date_from:
    #             if isinstance(req_date_from, str):
    #                 req_date_from = fields.Date.from_string(req_date_from)
    #             elif isinstance(req_date_from, datetime):
    #                 req_date_from = req_date_from.date()
    #
    #         if req_date_to:
    #             if isinstance(req_date_to, str):
    #                 req_date_to = fields.Date.from_string(req_date_to)
    #             elif isinstance(req_date_to, datetime):
    #                 req_date_to = req_date_to.date()
    #
    #         # Validate based on attachment presence
    #         if not has_attachment:
    #             if date_from and date_from <= today:
    #                 raise ValidationError(_(
    #                     "Cannot create Short Leave for previous or today dates (%s) without an attachment. "
    #                     "Please add an attachment to proceed." % date_from
    #                 ))
    #             if date_to and date_to <= today:
    #                 raise ValidationError(_(
    #                     "Cannot create Short Leave for previous or today dates (%s) without an attachment. "
    #                     "Please add an attachment to proceed." % date_to
    #                 ))
    #
    #             # Validate request dates if they exist
    #             if req_date_from and req_date_from <= today:
    #                 raise ValidationError(_(
    #                     "Request date from cannot be a Previous or today date without an attachment for Short Leave."
    #                 ))
    #             if req_date_to and req_date_to <= today:
    #                 raise ValidationError(_(
    #                     "Request date to cannot be a previous or today date without an attachment for Short Leave."
    #                 ))
    #         else:
    #             # With attachment, allow previous dates but still validate other constraints
    #             if req_date_from and req_date_to and req_date_from > req_date_to:
    #                 raise ValidationError(_(
    #                     "Request start date cannot be later than request end date."
    #                 ))

