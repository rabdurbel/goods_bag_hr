from io import BytesIO

from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
import base64
import xlsxwriter


class OutPunchMissing(models.TransientModel):
    _name = 'out.punch.missing'
    _description = "Missing Out Punch"

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    company = fields.Many2one('res.company', string="Company")
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')


    # def generate_report(self):
    #     """Generate a report of employees missing out punch or with early check-out."""
    #     # Domain to filter employees with open contracts in the specified company and date range
    #     domain = [
    #         ('contract_id.state', '=', 'open'),
    #         ('attendance_ids.check_out', '>=', self.date_from),
    #         ('attendance_ids.check_out', '<=', self.date_to),
    #     ]
    #     if self.company:
    #         domain.append(('company_id', '=', self.company.id))
    #     employees = self.env['hr.employee'].search(domain)
    #     company_wise_data = {}
    #
    #     for employee in employees:
    #         for attendance in employee.attendance_ids:
    #             # Check if the attendance date is within the specified range
    #             if self.date_from <= attendance.check_in.date() <= self.date_to:
    #                 # Determine the weekday of the attendance record
    #                 week_day = attendance.check_in.weekday()
    #                 # Retrieve the employee's work schedule for the day
    #                 work_schedule = employee.contract_id.resource_calendar_id
    #                 for schedule in work_schedule.attendance_ids.filtered(
    #                         lambda x: int(x.dayofweek) == week_day and x.day_period == 'morning'):
    #                     hour_to = schedule.hour_to  # The expected check-out time
    #
    #                     # Handle the case where hour_to is a float
    #                     if isinstance(hour_to, float):
    #                         hour_to_hours = int(hour_to)
    #                         hour_to_minutes = int((hour_to - hour_to_hours) * 60)
    #                     else:
    #                         hour_to_hours, hour_to_minutes = map(int, hour_to.split(':'))
    #
    #                     # Convert to datetime and subtract 15 minutes
    #                     hour_to_time = datetime.strptime(f"{hour_to_hours:02}:{hour_to_minutes:02}", '%H:%M')
    #                     adjusted_hour_to_time = hour_to_time - timedelta(minutes=15)
    #                     adjusted_hour_to = adjusted_hour_to_time.strftime('%H:%M')
    #
    #                     # Check if the employee is missing out punch or has early check-out
    #                     if not attendance.check_out or (
    #                             attendance.check_out.hour + attendance.check_out.minute / 60.0 < int(
    #                             adjusted_hour_to.split(':')[0]) + int(adjusted_hour_to.split(':')[1]) / 60.0):
    #                         company_id = employee.company_id.id
    #                         if company_id not in company_wise_data:
    #                             company_wise_data[company_id] = {
    #                                 'company_name': employee.company_id.name,
    #                                 'employees': {}
    #                             }
    #                         if employee.id not in company_wise_data[company_id]['employees']:
    #                             company_wise_data[company_id]['employees'][employee.id] = {
    #                                 'employee_name': employee.name,
    #                                 'employee_id': employee.employee_id_serial,
    #                                 'department': employee.department_id.name,
    #                                 'missing_dates': [],
    #                                 'out_punch_times': []
    #                             }
    #                         company_wise_data[company_id]['employees'][employee.id]['missing_dates'].append(
    #                             attendance.check_in.strftime('%d-%m-%Y')
    #                         )
    #                         company_wise_data[company_id]['employees'][employee.id]['out_punch_times'].append(
    #                             attendance.check_out.strftime('%d-%m-%Y %H:%M') if attendance.check_out else 'N/A'
    #                         )
    #                     break
    #
    #     # Prepare the data for report generation
    #     report_data = []
    #     for company_id, company_data in company_wise_data.items():
    #         report_data.append({
    #             'company_name': company_data['company_name'],
    #             'employees': company_data['employees']
    #         })
    #     print("report_data ", report_data)
    #     # Generate the report based on the report_data list
    #     self.generate_excel_report(report_data)
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'out.punch.missing',
    #         'target': 'new',
    #         'res_id': self.id
    #     }

    def generate_report(self):
        """Generate a report of employees with missing punches based on check-in and check-out times."""
        # Base domain to fetch employees with open contracts and attendance within the specified range
        domain = [
            ('contract_id.state', '=', 'open'),
            ('attendance_ids.check_in', '>=', self.date_from),
            ('attendance_ids.check_in', '<=', self.date_to),
        ]
        if self.company:
            domain.append(('company_id', '=', self.company.id))

        employees = self.env['hr.employee'].search(domain)
        company_wise_data = {}

        for employee in employees:
            missing_attendance_found = False  # Track if the employee has any missing punches

            for attendance in employee.attendance_ids:
                # Ensure the attendance record falls within the specified date range
                if self.date_from <= attendance.check_in.date() <= self.date_to:
                    check_in_time = attendance.check_in.time() if attendance.check_in else None
                    check_out_time = attendance.check_out.time() if attendance.check_out else None

                    # Determine missing punches
                    missing_in = None
                    missing_out = None

                    if not attendance.check_in or (
                            check_in_time and check_in_time >= datetime.strptime('12:00', '%H:%M').time()):
                        missing_in = attendance.check_in.strftime('%H:%M') if attendance.check_in else "N/A"

                    if not attendance.check_out or (
                            check_out_time and check_out_time <= datetime.strptime('17:00', '%H:%M').time()):
                        missing_out = attendance.check_out.strftime('%H:%M') if attendance.check_out else "N/A"

                    # If either missing_in or missing_out is identified, process the data
                    if missing_in or missing_out:
                        missing_attendance_found = True
                        company_id = employee.company_id.id

                        if company_id not in company_wise_data:
                            company_wise_data[company_id] = {
                                'company_name': employee.company_id.name,
                                'employees': {}
                            }

                        if employee.id not in company_wise_data[company_id]['employees']:
                            company_wise_data[company_id]['employees'][employee.id] = {
                                'employee_name': employee.name,
                                'employee_id': employee.employee_id_serial,
                                'department': employee.department_id.name,
                                'missing_in_punches': [],
                                'missing_out_punches': []
                            }

                        if missing_in:
                            company_wise_data[company_id]['employees'][employee.id]['missing_in_punches'].append(
                                attendance.check_in.strftime('%d-%m-%Y') + f" ({missing_in})"
                            )
                        if missing_out:
                            company_wise_data[company_id]['employees'][employee.id]['missing_out_punches'].append(
                                attendance.check_in.strftime('%d-%m-%Y') + f" ({missing_out})"
                            )
            # If no missing punches are found for the employee, skip adding them to the report
            if not missing_attendance_found:
                continue
        # Prepare the data for the report
        report_data = []
        for company_id, company_data in company_wise_data.items():
            report_data.append({
                'company_name': company_data['company_name'],
                'employees': company_data['employees']
            })
        # Generate Excel report
        self.generate_excel_report(report_data)
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'out.punch.missing',
            'target': 'new',
            'res_id': self.id
        }

    def generate_excel_report(self, report_data):
        """Generate an Excel report from the provided data."""
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet()
        # Create a format for the header
        header_format = workbook.add_format({'bold': True, 'font_size': 13, 'align': 'center', 'valign': 'vcenter', 'text_wrap': True})
        subheader_format = workbook.add_format({'bold': True, 'font_size': 11, 'align': 'center', 'valign': 'vcenter', 'text_wrap': True})
        cell_format = workbook.add_format({'text_wrap': True})
        # Report title and month name
        report_title = "Out Punch Missing Report"
        # Convert date_from to string if it is a date object
        if self.date_from:
            date_obj = datetime.combine(self.date_from, datetime.min.time())
            month_name = date_obj.strftime('%B %Y')
        else:
            month_name = 'Unknown Month'
        # Write report title
        worksheet.merge_range('A1:E1', f"{report_title} \n Month of {month_name}", header_format)
        worksheet.set_row(0, 30)

        row = 1
        # Set column widths (minimum width)
        worksheet.set_column('A:A', 15)  # Employee ID
        worksheet.set_column('B:B', 25)  # Employee Name
        worksheet.set_column('C:C', 20)  # Department
        worksheet.set_column('D:D', 50, cell_format)
        for company_data in report_data:
            # Write the company name
            worksheet.merge_range(row, 0, row, 3, f"Company: {company_data['company_name']}", header_format)
            row += 1
            # Write header
            worksheet.write(row, 0, 'Employee ID', subheader_format)
            worksheet.write(row, 1, 'Employee Name', subheader_format)
            worksheet.write(row, 2, 'Department', subheader_format)
            # worksheet.write(row, 3, 'Missing Dates')
            worksheet.write(row, 3, 'In Punch Missing', subheader_format)
            worksheet.write(row, 4, 'Out Punch Missing', subheader_format)
            row += 1
            for emp_id, emp_data in company_data['employees'].items():
                # Write employee details
                worksheet.write(row, 0, emp_data['employee_id'])
                worksheet.write(row, 1, emp_data['employee_name'])
                worksheet.write(row, 2, emp_data['department'])
                worksheet.write(row, 3, ', '.join(emp_data['missing_in_punches']), cell_format)
                worksheet.write(row, 4, ', '.join(emp_data['missing_out_punches']), cell_format)
                row += 1
            row += 1  # Add a blank row between companies
        workbook.close()
        output.seek(0)
        self.excel_file = base64.b64encode(output.read())
        self.file_name = 'Missing_Out_Punch_Report.xlsx'
