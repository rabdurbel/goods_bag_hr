from odoo import fields, models, api
import xlsxwriter
import base64
from io import BytesIO
from datetime import datetime, timedelta


class SalarySheetReports(models.TransientModel):
    _name = "salary.sheet.report.wizard"
    _description = "Salary Sheet Reports Wizard"

    mode = fields.Boolean(default=False, string="Single Employee",
                          help="This is toggle button move and on this button for print single employee payslip")
    company = fields.Many2one('res.company', string="Company", required=True)
    employee_id = fields.Many2one('hr.employee', string="Employee")
    department = fields.Char(related='employee_id.department_id.name', string="Department")
    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')

    def get_month_and_year(self, date_obj):
        # Extract the month name and year from the date object
        new_date_obj = date_obj + timedelta(days=6)
        month_name = new_date_obj.strftime("%B")  # Full month name
        year = new_date_obj.strftime("%Y")
        return month_name, year

    def calculate_total_days(self, date_from, date_to):
        # Calculate the total days in the date range (inclusive of both dates)
        total_days = (date_to - date_from).days + 1
        return total_days

    def calculate_weekend_days(self, employee_id, date_from, date_to):
        # Initialize the count of weekend days to 0.
        weekend_count = 0
        # Iterate through the dates in the date range.
        current_date = date_from
        while current_date <= date_to:
            # Check if the current day is Friday (4) or Saturday (5).
            if current_date.weekday() in [4, 5]:
                # Check if the employee has a contract and the corresponding field is True.
                if employee_id.contract_id and (current_date.weekday() == 4 and employee_id.contract_id.friday) or (
                        current_date.weekday() == 5 and employee_id.contract_id.saturday):
                    weekend_count += 1
            # Move to the next day.
            current_date += timedelta(days=1)
        return weekend_count

    # def calculate_leaves(self, employee_id, date_from, date_to):
    #     leaves = {
    #         'casual_leave': 0,
    #         'sick_leave': 0,
    #         # Add more leave types as needed
    #     }
    #     # Calculate leaves within the date range with 'state' = 'validate'
    #     leave_domain = [
    #         ('employee_id', '=', employee_id.id),
    #         ('holiday_status_id', 'in', ['Casual Leave', 'Sick Leave']),  # You can add other leave types as needed.
    #         ('state', '=', 'validate'),
    #         ('request_date_from', '>=', date_from),
    #         ('request_date_to', '<=', date_to),
    #     ]
    #     leave_data = self.env['hr.leave'].search(leave_domain)
    #     for leave in leave_data:
    #         if leave.holiday_status_id.name == 'Casual Leave':
    #             leaves['casual_leave'] += leave.number_of_days
    #         elif leave.holiday_status_id.name == 'Sick Leave':
    #             leaves['sick_leave'] += leave.number_of_days
    #         # Add more conditions for other leave types as needed
    #     return leaves

    def salary_sheet_report_generate(self):
        # Create a new Excel workbook and add a worksheet.
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet()

        # Define the headers for the table.
        headers = [
            "SL", "Id", "Name", "Designation", "Join Date", "Attendance days",
            "Basic", "H Rent", "Medical", "Transport", "Others", "Gross",
            "Absent Deduction", "Attendance salary", "Increment Arrear", "OT", "Allowance", "Salary Pay",
            "Advance", "TDS", "Lunch Cont.", "Total Deduction", "Consolidated", "Remarks"
        ]
        # Create a cell format for center-aligning text.
        header_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
        center_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
        report_title = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
        # Write the headers to the Excel worksheet.
        for col, header in enumerate(headers):
            worksheet.write(4, col, header, header_format)  # Start writing from row 3 (0-based index).

        # Fetch the company data and build the company address.
        active_company = self.company
        company_name = active_company.name
        street = active_company.street
        street2 = active_company.street2
        city = active_company.city
        country = active_company.country_id.name
        company_address = f"{street}, {street2}, {city}, {country}"
        month, year = self.get_month_and_year(self.date_from)
        # Merge the cells for the company name and address.
        worksheet.merge_range('A1:W1', company_name, report_title)  # Merge 8 columns for the company name.
        worksheet.merge_range('A2:W2', company_address, center_align_format)  # Merge 8 columns for the company address.
        worksheet.merge_range('A3:W3', f'Salary for the month of: {month}-{year} ', center_align_format)  # Merge 8 columns for the report name.
        # Merge the "Serial Number" row with the row below it.
        worksheet.merge_range('A4:A5', 'SL', center_align_format)
        worksheet.merge_range('B4:B5', 'ID', center_align_format)
        worksheet.merge_range('C4:C5', 'Name', center_align_format)
        worksheet.merge_range('D4:D5', 'Designation', center_align_format)
        worksheet.merge_range('E4:E5', 'Join Date', center_align_format)
        worksheet.merge_range('F4:F5', 'Attendance days', center_align_format)
        worksheet.merge_range('G4:Q4', 'Payable', center_align_format)
        worksheet.merge_range('R4:R5', 'Salary Pay', center_align_format)
        worksheet.merge_range('S4:V4', 'Deduction', center_align_format)
        worksheet.merge_range('W4:W5', 'Consolidated', center_align_format)
        worksheet.merge_range('X4:X5', 'Remarks', center_align_format)

        # You can now fetch the data and populate the table rows here.
        # Fetch the payslip data for the selected date range and employee (if specified).
        # payslip_domain = [
        #     ('date_from', '>=', self.date_from),
        #     ('date_to', '<=', self.date_to),
        #     ('contract_id.company_id', '=', self.company.id),
        #     '|',
        #     ('contract_id.cost_center', '=', False),  # Filter for contracts without cost_center
        #     ('contract_id.cost_center', '=', self.company.id),  # Filter for contracts with matching cost_center
        # ]
        payslip_domain = [
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to),
            '|',
            '&',
            ('contract_id.company_id', '=', self.company.id),
            ('contract_id.cost_center', '=', False),  # Filter for contracts without cost_center
            ('contract_id.cost_center', '=', self.company.id),  # Filter for contracts with matching cost_center
        ]
        if self.mode:
            payslip_domain.append(('employee_id', '=', self.employee_id.id))
        payslips = self.env['hr.payslip'].search(payslip_domain)
        # Group payslips by company and department.
        payslips_data = {}
        for payslip in payslips:
            department = payslip.contract_id.department_id
            if not department:
                continue  # Skip payslips without a department
            if department not in payslips_data:
                payslips_data[department] = []
            payslips_data[department].append(payslip)
        print("payslips_by_company", payslips_data)
        row = 5  # Start writing data from row 6 (0-based index).
        total_days = self.calculate_total_days(self.date_from, self.date_to)
        for department, department_payslips in payslips_data.items():
            # Fetch department name.
            department_name = department.name
            # Write department name in a row.
            # worksheet.write(row, 0, department_name, center_align_format)
            worksheet.merge_range(row, 0, row, 23, department_name)
            row += 1
            for payslip in department_payslips:
                # Fetch employee related data.
                employee = payslip.employee_id
                employee_name = employee.name
                employee_id = employee.employee_id_serial or False
                join_date = employee.initial_employment_date
                designation = employee.job_title
                basic_salary = payslip.line_ids.filtered(lambda line: line.code == 'BASIC').total,
                house_rent = payslip.line_ids.filtered(lambda line: line.code == 'HRA').total,
                medical = payslip.line_ids.filtered(lambda line: line.code == 'Medical').total,
                transport_allowance = payslip.line_ids.filtered(lambda line: line.code == 'TA').total,
                gross = payslip.line_ids.filtered(lambda line: line.code == 'GROSS').total,
                attendance_salary = payslip.line_ids.filtered(lambda line: line.code == 'PD').total,
                arrear = payslip.line_ids.filtered(lambda line: line.code == 'Arrear').total,
                arrear_ot = payslip.line_ids.filtered(lambda line: line.code == 'ArrearOT').total,
                allowance = payslip.line_ids.filtered(lambda line: line.code == 'Allowance').total,
                salary_pay = attendance_salary[0] + arrear[0] + arrear_ot[0] + allowance[0]
                total_public_holiday = payslip.worked_days_line_ids.filtered(
                    lambda work_line: work_line.code == 'public_holiday').number_of_days
                total_leave = payslip.worked_days_line_ids.filtered(
                    lambda work_line: work_line.code == 'approve_leave').number_of_days
                weekend_days = self.calculate_weekend_days(employee, self.date_from, self.date_to)
                attendance_weekends_public_holiday = payslip.worked_days_line_ids.filtered(
                    lambda work_line: work_line.code == 'work30').number_of_days
                print("work30 :", attendance_weekends_public_holiday)
                approved_leave = payslip.worked_days_line_ids.filtered(
                    lambda work_line: work_line.code == 'approve_leave').number_of_days
                print("approved_leave :", approved_leave)
                lieu_leave = payslip.worked_days_line_ids.filtered(
                    lambda work_line: work_line.code == 'lieu').number_of_days
                print("lieu_leave ", lieu_leave)
                present_days = attendance_weekends_public_holiday + approved_leave + lieu_leave
                rounded_present_days = round(present_days, 2)
                advance_deduction = payslip.line_ids.filtered(lambda line: line.code == 'Advance').total,
                print("advance_deduction", advance_deduction)
                absent_deduction = payslip.line_ids.filtered(lambda line: line.code == 'ABD').total
                print("absent_deduction", absent_deduction)
                tds_deduction = payslip.line_ids.filtered(lambda line: line.code == 'TDS').total,
                print("tds_deduction", tds_deduction)
                other_deduction = 0
                lunch_deduction = payslip.line_ids.filtered(lambda line: line.code == 'Meal').total,
                print("lunch_deduction", lunch_deduction)
                total_deduction = lunch_deduction[0] + tds_deduction[0] + other_deduction + advance_deduction[0]
                print("total_deduction", total_deduction)
                net_salary = payslip.line_ids.filtered(lambda line: line.code == 'NET').total,

                # Populate data in the worksheet row for the current employee.
                worksheet.write(row, 0, row - 5, center_align_format)  # Serial Number
                worksheet.write(row, 1, employee_id, center_align_format)  # Employee Id
                worksheet.write(row, 2, employee_name, center_align_format)  # Employee Name
                worksheet.write(row, 3, designation, center_align_format)  # Designation
                worksheet.write(row, 4, join_date, center_align_format)  # Join Date
                worksheet.write(row, 5, rounded_present_days, center_align_format)  # earned_day
                worksheet.write(row, 6, basic_salary[0], center_align_format)  # basic_salary
                worksheet.write(row, 7, house_rent[0], center_align_format)  # house rent
                worksheet.write(row, 8, medical[0], center_align_format)  # medical
                worksheet.write(row, 9, transport_allowance[0], center_align_format)  # conveyance
                worksheet.write(row, 10, '', center_align_format)  # conveyance
                worksheet.write(row, 11, gross[0], center_align_format)  # GROSS
                worksheet.write(row, 12, absent_deduction, center_align_format)  # total_absent
                worksheet.write(row, 13, attendance_salary[0], center_align_format)  # total_income
                worksheet.write(row, 14, arrear[0], center_align_format)  # increment arrear
                worksheet.write(row, 15, arrear_ot[0], center_align_format)  # increment arrear
                worksheet.write(row, 16, allowance[0], center_align_format)  # increment arrear
                worksheet.write(row, 17, salary_pay, center_align_format)  # increment arrear
                worksheet.write(row, 18, advance_deduction[0], center_align_format)  # advance_deduction
                worksheet.write(row, 19, tds_deduction[0], center_align_format)  # stamp_deduction
                worksheet.write(row, 20, lunch_deduction[0], center_align_format)  # other_deduction
                worksheet.write(row, 21, total_deduction, center_align_format)  # total_deduction
                worksheet.write(row, 22, net_salary[0], center_align_format)  # actual_earn_balance
                worksheet.write(row, 23, "          ", center_align_format)  # Signature
                # Populate other data for this employee, such as income details.
                # Increment the row for the next employee.
                row += 1

        # Close the workbook when done.
        workbook.close()
        # Save the Excel workbook as a binary field in the model.
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = 'salary_sheet_report.xlsx'  # You can change the file name as desired.
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'salary.sheet.report.wizard',
            'target': 'new',
            'res_id': self.id
        }
