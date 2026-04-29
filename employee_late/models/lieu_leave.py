from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class LieuLeave(models.Model):
    _inherit = 'hr.leave'
    _description = "Lieu leave management"

    lieu_available = fields.Many2one('hr.attendance', string="Lieu Available",
                                     domain="[('employee_id', '=', employee_id), "
                                             "('emp_status', '=', 'lieu'), "
                                             "('lieu_adjusted', '=', False)]"
                                     )
    lieu = fields.Boolean(default=False, string="Lieu")

    # lieu boolean field assigned for conditionally open lieu_available,
    # if record.holiday_status_id.name == 'Lieu Leave' then lieu field make true
    @api.onchange('holiday_status_id')
    def onchange_lieu(self):
        for record in self:
            if record.holiday_status_id.name == 'Lieu Leave':
                record.lieu = True
            else:
                record.lieu = False

    # check_constrains for lieu leave days count
    # lieu will applicable for one day most for one application
    @api.constrains('number_of_days', 'lieu_available')
    def _check_lieu_days_count(self):
        for rec in self:
            print("liu", rec.lieu_available)
            if rec.lieu:
                if rec.lieu_available:
                    if rec.holiday_status_id.name == "Lieu Leave" and rec.number_of_days > 1:
                        raise ValidationError(_("Lieu will be one day max !! Please Select one day"))
                    if rec.holiday_status_id.name == "Lieu Leave" and rec.lieu_available.lieu_adjust == 'half' and not rec.request_unit_half:
                        raise ValidationError(_("Cannot create one-day Lieu Leave Because Lieu Adjusted Half day"))
                else:
                    raise ValidationError(_("No available Lieu or select lieu"))

    def lieu_adjust(self):
        attendance = self.env['hr.attendance'].search(
            [('employee_id', '=', self.lieu_available.employee_id.id), ('check_in', '=', self.lieu_available.check_in)])
        for record in self:
            new_comment = self.request_date_from
            if record.holiday_status_id.name == 'Lieu Leave' and record.lieu_available and record.request_unit_half:
                if attendance and attendance.lieu_adjust == 'half':
                    attendance.write({
                        'lieu_adjust': 'full',
                        'lieu_adjusted': True,
                        'comment': f"{attendance.comment or ''}\n \n{new_comment}",
                    })
                else:
                    attendance.write({
                        'lieu_adjust': 'half',
                        'lieu_adjusted': False,
                        'comment': f"{attendance.comment or ''}\n \n{new_comment}",
                    })
            elif attendance:
                # If not requesting half and attendance record exists, update to 'full' if it's currently 'half'
                attendance.write({
                    'lieu_adjust': 'full',
                    'lieu_adjusted': True,
                    'comment': f"{attendance.comment or ''}\n \n{new_comment}",
                })


# This is for show lieu date only we don't want to show date and times like "Abu Hayat Sumon from 2024-03-01 to 2024-03-01"
class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    def name_get(self):
        result = []
        for record in self:
            employee_name = record.employee_id.name

            # Safely get dates
            check_in_date = record.check_in.date() if record.check_in else None
            check_out_date = record.check_out.date() if record.check_out else None

            # Format strings
            check_in_str = fields.Date.to_string(check_in_date) if check_in_date else "No Check-in"
            check_out_str = fields.Date.to_string(check_out_date) if check_out_date else "No Check-out"

            # Create name
            name = f"{employee_name} from {check_in_str} to {check_out_str}"
            result.append((record.id, name))

        return result

    # def name_get(self):
    #     result = []
    #     for record in self:
    #         employee_name = record.employee_id.name
    #         check_in_date = fields.Date.to_string(fields.Date.from_string(record.check_in.date()))
    #         check_out_date = fields.Date.to_string(fields.Date.from_string(record.check_out.date()))
    #         if check_in_date == check_out_date:
    #             name = f"{employee_name} from {check_in_date} to {check_out_date}"
    #         else:
    #             name = f"{employee_name} from {check_in_date} to {check_out_date}"
    #         result.append((record.id, name))
    #     return result
