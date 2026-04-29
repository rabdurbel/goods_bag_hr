from odoo import api, fields, models, exceptions, _
from datetime import datetime, timedelta


class HolidaysAllocation(models.Model):
    """ Inherited leave allocation"""
    _inherit = 'hr.leave'

    company_id = fields.Many2one('res.company',related="employee_id.company_id", string="Company", store=True)
    leave_hours = fields.Float(string="Leave Hours", compute="_compute_leave_hours", store=True)

    @api.depends('request_hour_from', 'request_hour_to')
    def _compute_leave_hours(self):
        for record in self:
            if record.request_hour_from and record.request_hour_to:
                # Get the selected hours for request_hour_from and request_hour_to
                from_hour = float(record.request_hour_from)
                to_hour = float(record.request_hour_to)
                # Calculate the time difference in hours
                leave_hours = to_hour - from_hour
                print("leave_hours :", leave_hours)
                record.leave_hours = leave_hours

    def action_validate(self):
        res = super(HolidaysAllocation, self).action_validate()
        for record in self:
            if record.employee_id and record.request_date_from and record.request_hour_from:
                request_datetime = fields.Datetime.from_string(record.request_date_from)
                request_datetime += timedelta(hours=float(record.request_hour_from))
                print("request_datetime ", request_datetime)
                request_date_only = request_datetime.date()
                attendance_record = self.env['hr.attendance'].search([
                    ('employee_id', '=', record.employee_id.id),
                    ('check_in', '>=', request_date_only),
                    ('check_in', '<=', request_date_only)
                ], limit=1)
                print("attendance_record :", attendance_record)
                print("check_in ", attendance_record.check_in)
                if attendance_record and record.request_unit_hours and attendance_record.check_in > request_datetime:
                    print("true")
                    try:
                        # Check if the write operation is triggered
                        attendance_record.write({
                            'check_in': request_datetime,
                            'custom_check_in': request_datetime - timedelta(hours=6)
                        })
                        print("Updated check_in ", attendance_record.check_in)
                    except Exception as e:
                        print(f"Error updating check_in: {e}")
        return res

    # @api.model
    # def get_employees_days(self, employee_ids):
    #     current_year = datetime.now().year
    #     result = super(HolidaysAllocation, self).get_employees_days(employee_ids)
    #
    #     requests = self.search([
    #         ('employee_id', 'in', employee_ids),
    #         ('state', 'in', ['confirm', 'validate1', 'validate']),
    #         ('request_date_from', '>=', f'{current_year}-01-01'),
    #         ('request_date_from', '<=', f'{current_year}-12-31'),
    #     ])
    #
    #     allocations = self.env['hr.leave.allocation'].search([
    #         ('employee_id', 'in', employee_ids),
    #         ('state', 'in', ['confirm', 'validate1', 'validate']),
    #         ('validated_from', '>=', f'{current_year}-01-01'),
    #         ('validated_from', '<=', f'{current_year}-12-31'),
    #     ])
    #
    #     for request in requests:
    #         status_dict = result[request.employee_id.id][request.holiday_status_id.id]
    #         status_dict['virtual_remaining_leaves'] -= (request.number_of_hours_display
    #                                                     if request.leave_type_request_unit == 'hour'
    #                                                     else request.number_of_days)
    #         if request.state == 'validate':
    #             status_dict['leaves_taken'] += (request.number_of_hours_display
    #                                             if request.leave_type_request_unit == 'hour'
    #                                             else request.number_of_days)
    #             status_dict['remaining_leaves'] -= (request.number_of_hours_display
    #                                                 if request.leave_type_request_unit == 'hour'
    #                                                 else request.number_of_days)
    #
    #     for allocation in allocations:
    #         status_dict = result[allocation.employee_id.id][allocation.holiday_status_id.id]
    #         status_dict['max_leaves'] += (allocation.number_of_hours_display
    #                                       if allocation.type_request_unit == 'hour'
    #                                       else allocation.number_of_days)
    #         status_dict['remaining_leaves'] += (allocation.number_of_hours_display
    #                                             if allocation.type_request_unit == 'hour'
    #                                             else allocation.number_of_days)
    #         status_dict['virtual_remaining_leaves'] += (allocation.number_of_hours_display
    #                                                     if allocation.type_request_unit == 'hour'
    #                                                     else allocation.number_of_days)
    #     return result
