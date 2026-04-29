from odoo import api, fields, models, exceptions, _
from odoo.exceptions import AccessError, UserError, ValidationError
from dateutil.relativedelta import relativedelta


class HolidaysAllocation(models.Model):
    """ Inherited leave allocation"""
    _inherit = 'hr.leave.allocation'

    company_id = fields.Many2one('res.company', related="employee_id.company_id", string="Company", store=True)

    def back_to_draft(self):
        for rec in self:
            rec.state = 'draft'
#     def _check_probationary_validity(self, employee_id):
#         # probation period not checking now
#         employee = employee_id
#         joining_date = employee.initial_employment_date
#         today = fields.Date.today()
#         probationary_period = employee.probation_period.length
# 
#         date_diff = relativedelta(fields.Date.from_string(today), fields.Date.from_string(joining_date))
#         month_diff = (date_diff.years * 12) + (date_diff.months) + (date_diff.days * 0.032854)
#         if month_diff < probationary_period:
#             number_of_days = 0.0
#             return number_of_days
#         else:
#             pass

#     def _prepare_holiday_values(self, employee):
#         self.ensure_one()
#         number_of_days = self._check_probationary_validity(employee)
#         values = {
#             'name': self.name,
#             'holiday_type': 'employee',
#             'holiday_status_id': self.holiday_status_id.id,
#             'notes': self.notes,
#             'number_of_days': number_of_days if number_of_days == 0.00 else self.number_of_days,
#             'parent_id': self.id,
#             'employee_id': employee.id,
#             'allocation_type': self.allocation_type,
#             'date_to': self.date_to,
#             'interval_unit': self.interval_unit,
#             'interval_number': self.interval_number,
#             'number_per_interval': self.number_per_interval,
#             'unit_per_interval': self.unit_per_interval,
#         }
#         return values
