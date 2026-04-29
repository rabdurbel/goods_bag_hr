from odoo import models, fields, api


class UpdateOTHoursWizard(models.TransientModel):
    _name = 'update.ot.hours.wizard'
    _description = 'Update OT Hours Wizard'

    company_id = fields.Many2one('res.company', string="Company")
    employee_id = fields.Many2one('hr.employee', string="Employee")
    ot_hour = fields.Float(string="OT Hour")
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")

    # def action_update_ot_hours(self):
    #     # যদি employee দেওয়া থাকে
    #     if self.employee_id:
    #         updated_records = self.env['hr.attendance'].update_employee_ot_hours(
    #             employee_id=self.employee_id.id,
    #             ot_hour=self.ot_hour,
    #             date_from=self.date_from,
    #             date_to=self.date_to
    #         )
    #     else:
    #         # employee না দিলে company অনুযায়ী সব employee-র জন্য আপডেট
    #         updated_records = self.env['hr.attendance'].update_filtered_ot_hours(
    #             company_id=self.company_id.id if self.company_id else False,
    #             date_from=self.date_from,
    #             date_to=self.date_to,
    #             ot_hour=self.ot_hour,
    #         )
    #
    #     total_updated = len(updated_records)
    #     if total_updated:
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'Success',
    #                 'message': f'{total_updated} records successfully updated!',
    #                 'type': 'success',
    #                 'sticky': False,
    #             },
    #         }
    #     else:
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'No Records Found',
    #                 'message': 'No records were found for the specified filters.',
    #                 'type': 'warning',
    #                 'sticky': False,
    #             },
    #         }

    def action_update_ot_hours(self):
        if self.employee_id :
            # Update OT hours for a specific employee
            updated_records = self.env['hr.attendance'].update_employee_ot_hours(
                employee_id=self.employee_id.id,
                ot_hour = self.ot_hour,
                date_from=self.date_from,
                date_to=self.date_to
            )
        else:
            # Update OT hours for all employees in the company
            updated_records = self.env['hr.attendance'].update_filtered_ot_hours(
                company_id=self.company_id.id,
                date_from=self.date_from,
                date_to=self.date_to,
                ot_hour=self.ot_hour,
            )
        # Calculate the number of records updated
        total_updated = len(updated_records)
        if total_updated:
            # Show a success message if records were updated
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Success',
                    'message': f'{total_updated} records successfully updated!',
                    'type': 'success',
                    'sticky': False,  # The message will disappear after a while
                },
            }
        else:
            # Show a warning message if no records were found to update
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'No Records Found',
                    'message': 'No records were found for the specified filters.',
                    'type': 'warning',
                    'sticky': False,
                },
            }


