from odoo import models, fields, _
from odoo.exceptions import ValidationError


class DailyAttendanceReportWizard(models.TransientModel):
    _name = 'daily.attendance.report.wizard'
    _description = "this model for report of daily attendance report"

    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    company = fields.Many2one('res.company', string="Company")

    def action_daily_attendance_report(self):
        if self.company:
            # If a specific company is selected, filter the data for that company
            company_data = self.env['res.company'].search([('id', '=', self.company.id)])
        else:
            # If no company is selected, fetch data for all companies
            company_data = self.env['res.company'].search([])
        # Initialize a dictionary to store data for each company
        company_data_dict = {}
        for company in company_data:
            # Create a key for the company in the dictionary
            company_key = company.name
            all_employees = self.env['hr.employee'].search(
                [('company_id', '=', company.id), ('contract_ids.state', '=', 'open')])
            attendances = self.env['hr.attendance'].search([('check_in', '>=', self.date_from),
                                                            ('check_in', '<=', self.date_to),
                                                            ('employee_id.company_id', '=', company.id)])
            # Create a list of names of present employees
            present_employee_names = [attendance.employee_id.name for attendance in attendances]
            # Find absent employees by comparing all employees with present employees
            absent_employee_names = [employee.name for employee in all_employees if employee.name not in present_employee_names]
            employees = []
            lates = []
            for attendance in attendances:
                employees.append(attendance.employee_id.name)
                if attendance.late_check_in > 0:
                    lates.append(attendance.employee_id.name)
            total_present = len(employees)
            total_late = len(lates)
            manpower = self.env['hr.employee'].search_count([('company_id', '=', company.id), ('contract_ids.state', '=', 'open')])
            leaves = self.env['hr.leave'].search([('request_date_from', '>=', self.date_from),
                                                  ('request_date_from', '<=', self.date_to),
                                                  ('employee_id.company_id', '=', company.id)])
            leave_details = []
            lieu_details = []
            sick_details = []
            for leave in leaves:
                if leave.holiday_status_id.name == 'Casual Leave':
                    leave_details.append(leave.employee_id.name)
                if leave.holiday_status_id.name == 'Lieu Leave':
                    lieu_details.append(leave.employee_id.name)
                if leave.holiday_status_id.name == 'Sick Leave':
                    sick_details.append(leave.employee_id.name)
            total_leave = len(leave_details)
            total_lieu = len(lieu_details)
            total_sick = len(sick_details)
            absent = manpower - total_present - total_sick - total_leave
            # Store data for the company in the dictionary
            company_data_dict[company_key] = {
                'total_present': total_present,
                'manpower': manpower,
                'sick_details': sick_details,
                'total_sick': total_sick,
                'absent': absent,
                'leave_details': leave_details,
                'total_leave': total_leave,
                'lieu_details': lieu_details,
                'total_lieu': total_lieu,
                'lates': lates,
                'total_late': total_late,
                'absent_employee_names': absent_employee_names,
            }
        # Pass the company-wise data to the report template
        datas = {
            'form': self.read()[0],
            'company_data_dict': company_data_dict,
            'date_from': self.date_from,
            'date_to': self.date_to
        }
        print("data", datas)
        return self.env.ref('corporate_hr_reports.action_daily_attendance_report').report_action(self, data=datas)

    # daily attendance report wizard for report
    # def action_daily_attendance_report(self):
    #     company_data = self.env['res.company'].search([])
    #     print("company data", company_data)
    #     attendances = self.env['hr.attendance'].search([('check_in', '>=', self.date_from),
    #                                                     ('check_in', '<=', self.date_to)])
    #     print("attendances", attendances)
    #     employees = []
    #     lates = []
    #     for attendance in attendances:
    #         if self.company:
    #             if self.company.name == attendance.employee_id.company_id.name:
    #                 employees.append(attendance.employee_id.name)
    #             if attendance.late_check_in > 0 and attendance.employee_id.company_id.name == self.company.name:
    #                 lates.append(attendance.employee_id.name)
    #         else:
    #             # employees.append(attendance.employee_id.name)
    #             raise ValidationError(_("Please Select a Company"))
    #
    #     print("employees", employees)
    #     total_present = len(employees)
    #     print("total_present", total_present)
    #     total_late = len(lates)
    #     print("late_attendances", lates)
    #     print("Total Late", total_late)
    #     manpower = self.env['hr.employee'].search_count([('company_id', '=', self.company.id)])
    #     print("manpower of company", manpower)
    #     leaves = self.env['hr.leave'].search([('request_date_from', '>=', self.date_from),
    #                                           ('request_date_from', '<=', self.date_to)])
    #     print("leave-----------", leaves)
    #     leave_details = []
    #     lieu_details = []
    #     for leave in leaves:
    #         if self.company:
    #             if self.company.name == leave.employee_id.company_id.name and leave.holiday_status_id.name == 'Casual Leave':
    #                 leave_details.append(leave.employee_id.name)
    #             if self.company.name == leave.employee_id.company_id.name and leave.holiday_status_id.name == 'Lieu Leave':
    #                 lieu_details.append(leave.employee_id.name)
    #         else:
    #             # leave_details.append(leave.employee_id.name)
    #             raise ValidationError(_("Please Select a Company"))
    #     total_leave = len(leave_details)
    #     total_lieu = len(lieu_details)
    #     sick_leave_attendances = self.env['custom.attendance'].search([('date_time', '>=', self.date_from),
    #                                                                    ('date_time', '<=', self.date_to)])
    #     print("sick attendances", sick_leave_attendances)
    #     sick_details = []
    #     for sick in sick_leave_attendances:
    #         if self.company:
    #             if self.company.name == sick.employee.company_id.name:
    #                 sick_details.append(sick.employee.name)
    #         else:
    #             # sick_details.append(sick.employee.name)
    #             raise ValidationError(_("Please Select a Company"))
    #     print("sick details", sick_details)
    #     total_sick = len(sick_details)
    #     print("total_sick", total_sick)
    #     companies = []
    #     for company in company_data:
    #         if self.company:
    #             if self.company.name == company.name:
    #                 companies.append(company.name)
    #         else:
    #             # companies.append(company.name)
    #             raise ValidationError(_("Please Select a Company"))
    #     print("company", companies)
    #     absent = manpower - total_present - total_sick - total_leave
    #     datas = {
    #         'form': self.read()[0],
    #         'total_present': total_present,
    #         'manpower': manpower,
    #         'sick_details': sick_details,
    #         'total_sick': total_sick,
    #         'companies': companies,
    #         'absent': absent,
    #         'leave_details': leave_details,
    #         'total_leave': total_leave,
    #         'lieu_details': lieu_details,
    #         'total_lieu': total_lieu,
    #         'lates': lates,
    #         'total_late': total_late,
    #         'date_from': self.date_from,
    #         'date_to': self.date_to
    #     }
    #     print("data", datas)
    #     return self.env.ref('corporate_hr_reports.action_daily_attendance_report').report_action(self, data=datas)
