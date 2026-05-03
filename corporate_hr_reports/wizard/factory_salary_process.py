from odoo import models, fields, api
import xlsxwriter
import base64
from io import BytesIO
from datetime import datetime, timedelta, date
import xlwt
from calendar import month_name
from calendar import monthrange
from pytz import timezone, UTC
import pytz
import math


class FactorySalarySheetReports(models.TransientModel):
    _name = "factory.salary.sheet.report.wizard"
    _description = "factory Salary Sheet Reports Wizard"

    mode = fields.Boolean(default=False, string="Single Employee",
                          help="This is toggle button move and on this button for print single employee payslip")
    company = fields.Many2one('res.company', string="Company", required=True, domain="[('salary_type', '=', True)]")
    employee_id = fields.Many2one('hr.employee', string="Employee")
    department = fields.Char(related='employee_id.department_id.name', string="Department")
    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)

    @api.onchange('month_selection', 'year')
    def _onchange_month_year(self):
        if self.month_selection and self.year:
            month_index = int(self.month_selection)
            # Calculate date_from and date_to based on selected month and year
            _, last_day = monthrange(int(self.year), month_index)
            self.date_from = f"{self.year}-{month_index:02d}-01"
            self.date_to = f"{self.year}-{month_index:02d}-{last_day}"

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

    ### MOnthly day bacis salary

    # def salary_sheet_report_generate(self):
    #     # Create a new Excel workbook and add a worksheet.
    #     output = BytesIO()
    #     workbook = xlsxwriter.Workbook(output)
    #     worksheet = workbook.add_worksheet()
    #     # Create a new worksheet for the second table
    #     worksheet2 = workbook.add_worksheet()
    #     headers2 = ["sl", "Particulars", "No of Human Resources", "Gross Salary", "Absent/Late Dedct",
    #                 "Attendance Salary", "Inc Arrear",
    #                 "Arrear Salary", "Other Allowance", "Total Salary", "Advance/Shortage Deduct", "TDS",
    #                 "Lunch Contr.", "Net pay"]
    #     header_format2 = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     for col, header in enumerate(headers2):
    #         worksheet2.write(4, col, header, header_format2)
    #     # Define the headers for the table.
    #     headers = [
    #         "SL", "Id", "Name", "Designation", "Join Date", "Payable days",
    #         "Basic", "H Rent", "Medical", "Conveyance", "Food Allow", "Gross", "Attend Bonus", "Total Gross",
    #         "Absent/Late", "Attend salary", "Inc Arrear", "OT Rate", "OT Hour", "OT", "Allowance", "Salary Pay",
    #         "Advance", "TDS", "Lunch Cont.", "Total Deduct", "Net Pay", "Remarks"
    #     ]
    #     # Create a cell format for center-aligning text.
    #     header_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     header_format.set_font_size(8)
    #     center_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     center_align_format.set_font_size(9)
    #     left_align_format = workbook.add_format({'align': 'left', 'valign': 'vcenter'})
    #     left_align_format.set_font_size(9)
    #     right_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
    #     right_align_format.set_font_size(9)
    #     report_title = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
    #     num_columns = len(headers)
    #     signature_format = xlwt.easyxf('font:height 200;align: horiz center; font:bold 1')
    #     signature_format.alignment.vert = xlwt.Alignment.VERT_BOTTOM
    #     # Write the headers to the Excel worksheet.
    #     for col, header in enumerate(headers):
    #         worksheet.write(4, col, header, header_format)  # Start writing from row 3 (0-based index).
    #
    #     # Fetch the company data and build the company address.
    #     active_company = self.company
    #     company_name = active_company.name
    #     street = active_company.street
    #     street2 = active_company.street2
    #     city = active_company.city
    #     country = active_company.country_id.name
    #     company_address = f"{street}, {street2}, {city}, {country}"
    #     month, year = self.get_month_and_year(self.date_from)
    #     # Merge the cells for the company name and address.
    #     worksheet.merge_range('A1:W1', company_name, report_title)  # Merge 8 columns for the company name.
    #     worksheet2.merge_range('A1:N1', company_name, report_title)
    #     worksheet.merge_range('A2:W2', company_address, center_align_format)  # Merge 8 columns for the company address.
    #     worksheet2.merge_range('A2:N2', company_address, center_align_format)
    #     worksheet2.merge_range('A3:N3', f'Salary Summary Sheet', center_align_format)
    #     worksheet.merge_range('A3:W3', f'Salary for the month of: {month}-{year} ',
    #                           center_align_format)  # Merge 8 columns for the report name.
    #     worksheet2.merge_range('A4:N4', f'Salary for the month of: {month}-{year} ', center_align_format)
    #     # Merge the "Serial Number" row with the row below it.
    #     worksheet.merge_range('A4:A5', 'SL', center_align_format)
    #     worksheet.merge_range('B4:B5', 'ID', center_align_format)
    #     worksheet.merge_range('C4:C5', 'Name', center_align_format)
    #     worksheet.merge_range('D4:D5', 'Designation', center_align_format)
    #     worksheet.merge_range('E4:E5', 'Join Date', center_align_format)
    #     worksheet.merge_range('F4:F5', 'Payable days', center_align_format)
    #     worksheet.merge_range('G4:U4', 'Payable', center_align_format)
    #     worksheet.merge_range('V4:V5', 'Salary Pay', center_align_format)
    #     worksheet.merge_range('W4:Z4', 'Deduction', center_align_format)
    #     worksheet.merge_range('AA4:AA5', 'Net Pay', center_align_format)
    #     worksheet.merge_range('AB4:AB5', 'Remarks', center_align_format)
    #     active_employee = self.env['hr.employee'].search([('contract_ids.state', '=', 'open'),
    #                                                       ('contract_ids.cost_center', '=', self.company.id)
    #                                                       ])
    #     # Group payslips by company and department.
    #     employees_data = {}
    #     for employee in active_employee:
    #         department = employee.department_id
    #         if not department:
    #             continue  # Skip payslips without a department
    #         if department not in employees_data:
    #             employees_data[department] = []
    #         employees_data[department].append(employee)
    #     print("payslips_by_company", employees_data)
    #     sorted_departments = sorted(employees_data.keys(), key=lambda x: x.department_priority)
    #     row = 4  # Start writing data from row 6 (0-based index).
    #
    #     # Set fixed monthly base days to 31
    #     MONTHLY_BASE_DAYS = 30
    #
    #     # we get payable days data from attendance.details model
    #     attendance_details = self.env['attendance.details'].search(
    #         [('employee_id', 'in', [employee.employee_id_serial for employee in active_employee]),
    #          ('date_from', '>=', self.date_from),
    #          ('date_to', '<=', self.date_to)
    #          ])
    #     attendance_details_dict = {record.employee_id: record for record in attendance_details}
    #     print("attendance_details_dict ", attendance_details_dict)
    #     # ============= grand total for each item ======================
    #     emp_salary = []
    #     grand_consolidated_sum = 0
    #     grand_basic = 0
    #     grand_hrent = 0
    #     grand_medical = 0
    #     grand_transport = 0
    #     grand_food_allow = 0
    #     grand_others = 0
    #     grand_gross = 0
    #     grand_attendance_bonus = 0
    #     grand_total_gross = 0
    #     grand_absent = 0
    #     grand_attendance_salary = 0
    #     grand_inc_arrear = 0
    #     grand_ot = 0
    #     grand_allowance = 0
    #     grand_salarypay = 0
    #     grand_advance = 0
    #     grand_tds = 0
    #     grand_lunch = 0
    #     grand_latededuct = 0
    #     grand_deduction = 0
    #     department_data_list = []
    #
    #     for department in sorted_departments:
    #         department_employees = employees_data[department]
    #         # Fetch department name.
    #         department_name = department.name
    #         # =========Initialize a variable to store department wise sum for each item ==========
    #         department_consolidated_sum = 0
    #         total_basic_of_department = 0
    #         total_hrent_of_department = 0
    #         total_medical_of_department = 0
    #         total_transport_of_department = 0
    #         total_food_allow_of_department = 0
    #         total_others_of_department = 0
    #         total_gross_of_department = 0
    #         total_attendance_bonus_of_department = 0
    #         total_total_gross_of_department = 0
    #         total_absent_of_department = 0
    #         total_attendance_salary_of_department = 0
    #         total_inc_arrear_of_department = 0
    #         total_ot_of_department = 0
    #         total_allowance_of_department = 0
    #         total_salarypay_of_department = 0
    #         total_advance_of_department = 0
    #         total_tds_of_department = 0
    #         total_lunch_of_department = 0
    #         total_latededuct_of_department = 0
    #         total_deduction_of_department = 0
    #
    #         row += 1
    #         # emp_salary = []
    #         for employee in department_employees:
    #             arrear_ot = 0
    #             arrear_ot_hour = self.calculate_total_ot_hours(employee, self.date_from, self.date_to)
    #             if arrear_ot_hour > 0:
    #                 arrear_ot = math.ceil(employee.ot_hour_rate * arrear_ot_hour)
    #             ot_hour_rate = employee.ot_hour_rate
    #             attendance_detail = attendance_details_dict.get(employee.employee_id_serial)
    #             print("attendance_detail ------------", attendance_detail)
    #
    #             if attendance_detail:
    #                 payable_days = attendance_detail.payable_days
    #                 absent_days = attendance_detail.absent_days
    #                 total_leave_days = attendance_detail.total_leave_days
    #                 total_late_days = attendance_detail.late_days
    #             else:
    #                 payable_days = 0
    #                 absent_days = 0
    #                 total_leave_days = 0
    #                 total_late_days = 0
    #
    #             # Calculate absent/late days based on 31 days month
    #             absent_late_days = MONTHLY_BASE_DAYS - payable_days
    #
    #             # Fetch employee related data.
    #             employee = employee
    #             payroll_component = self.get_payroll_components(employee)
    #             employee_name = employee.name
    #             job_grade = employee.job_grade.id
    #             employee_id = employee.employee_id_serial or False
    #             join_date = employee.initial_employment_date
    #             if employee.initial_employment_date:
    #                 join_date = employee.initial_employment_date
    #                 join_date_formatted = join_date.strftime('%d-%m-%Y')
    #             else:
    #                 join_date_formatted = None
    #             designation = employee.job_title
    #             total_late_days = attendance_detail.late_days if attendance_detail else 0
    #             deduction_day = total_late_days // 3
    #             basic_salary = payroll_component['basic']
    #             house_rent = payroll_component['house_rent']
    #             medical = payroll_component['medical']
    #             transport_allowance = payroll_component['transport_allowance']
    #             food_allow = payroll_component['food_allowance']
    #             gross = employee.contract_id.wage,
    #
    #             # Calculate daily salary based on 31 days month
    #             daily_salary = gross[0] / MONTHLY_BASE_DAYS
    #
    #             # Attendance bonus logic (keeping as is)
    #             # কোম্পানি আইডি ৩৪ এর জন্য আলাদা লজিক
    #             attendance_bonus = 0
    #             if self.company.id == 34:
    #             # Company ID 34 এর জন্য লজিক
    #                 if absent_days == 1 or total_leave_days == 1 or total_late_days == 1:
    #                     attendance_bonus = 250
    #                 elif absent_days > 1 or total_leave_days > 1 or total_late_days > 1:
    #                     attendance_bonus = 0
    #                 elif payable_days == 0:
    #                     attendance_bonus = 0
    #                 else:
    #                     attendance_bonus = 500
    #             else:
    #                 # অন্যান্য সব কোম্পানির জন্য লজিক
    #                 # আপনার দেওয়া লজিক অনুযায়ী সব সময় 0
    #                 if absent_days > 0 or total_leave_days > 3 or total_late_days > 2 or payable_days == 0:
    #                     attendance_bonus = 0
    #                 else:
    #                     attendance_bonus = 500  # সব সময় 0 ই হবে
    #
    #             # if absent_days > 0 or total_leave_days > 3 or total_late_days > 2:
    #             #     attendance_bonus = 0
    #             # else:
    #             #     attendance_bonus = 500  # You can set your attendance bonus value here if needed
    #
    #             total_gross = gross[0] + attendance_bonus
    #
    #             # Calculate attendance salary based on payable days only
    #             attendance_salary = round(payable_days * daily_salary, 2)
    #
    #             # Calculate absent/late deduction
    #             # if absent_late_days <= 5:
    #             #     if join_date and join_date < self.date_from:
    #             #         absent_deduction = round(absent_late_days * (basic_salary / MONTHLY_BASE_DAYS))
    #             #     else:
    #             #         absent_deduction = round(absent_late_days * daily_salary)
    #             # else:
    #             #     absent_deduction = round(absent_late_days * daily_salary)
    #
    #             absent_deduction = 0
    #             absent_daily_salary = basic_salary / 30
    #             if self.company.id == 34:
    #                 # Company 34 এর জন্য লজিক
    #                 if absent_late_days > 0:
    #                     absent_deduction = round(absent_late_days * absent_daily_salary)
    #                 else:
    #                     absent_deduction = 0
    #             else:
    #                 # অন্যান্য সব কোম্পানির জন্য লজিক
    #                 if absent_late_days <= 5:
    #                     if join_date and join_date < self.date_from:
    #                         absent_deduction = round(absent_late_days * (basic_salary / MONTHLY_BASE_DAYS))
    #                     else:
    #                         absent_deduction = round(absent_late_days * daily_salary)
    #                 else:
    #                     # যদি absent_late_days 5 এর বেশি হয়, তাহলে কোনো কাটতি হবে না অথবা আপনার প্রয়োজন অনুযায়ী সেট করুন
    #                     absent_deduction = 0  # অথবা অন্য কোনো লজিক
    #
    #             # Calculate allowance based on payable days
    #             total_allowances = employee.contract_id.allowance,
    #             allowance = round((total_allowances[0] / MONTHLY_BASE_DAYS) * payable_days)
    #
    #             # Get other components
    #             arrear = employee.contract_id.arrear,
    #             arrear_other = employee.contract_id.arrear_ot,
    #
    #             # Calculate salary pay based on payable days
    #             salary_pay = round(total_gross + arrear[0] + arrear_ot + arrear_other[0] + allowance - absent_deduction)
    #
    #             # Deductions
    #             advance_deduction = employee.contract_id.advance,
    #             late_deduction_salary = round(deduction_day * daily_salary)
    #             tds_deduction = employee.contract_id.tds_amount,
    #             other_deduction = 0
    #             lunch_deduction = self.get_employee_meal_cost(employee_id, self.date_from, self.date_to)
    #
    #             total_deduction = lunch_deduction + tds_deduction[0] + other_deduction + advance_deduction[0]
    #             net_salary = round(max(salary_pay - total_deduction, 0))
    #
    #             # Populate data in the worksheet row for the current employee.
    #             worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
    #             worksheet.write(row, 1, employee_id, center_align_format)  # Employee Id
    #             worksheet.write(row, 2, employee_name, left_align_format)  # Employee Name
    #             worksheet.write(row, 3, designation, left_align_format)  # Designation
    #             worksheet.write(row, 4, join_date_formatted, center_align_format)  # Join Date
    #             worksheet.write(row, 5, "{:.2f}".format(payable_days), center_align_format)  # Payable days
    #             worksheet.write(row, 6, basic_salary, center_align_format)  # basic_salary
    #             worksheet.write(row, 7, house_rent, center_align_format)  # house rent
    #             worksheet.write(row, 8, medical, center_align_format)  # medical
    #             worksheet.write(row, 9, transport_allowance, center_align_format)  # conveyance
    #             worksheet.write(row, 10, food_allow, center_align_format)  # food allowance
    #             worksheet.write(row, 11, gross[0], center_align_format)  # GROSS
    #             worksheet.write(row, 12, attendance_bonus, center_align_format)
    #             worksheet.write(row, 13, total_gross, center_align_format)
    #             worksheet.write(row, 14, absent_deduction, center_align_format)  # total_absent
    #             worksheet.write(row, 15, attendance_salary, center_align_format)  # attendance salary
    #             worksheet.write(row, 16, arrear[0], center_align_format)  # increment arrear
    #             worksheet.write(row, 17, ot_hour_rate, center_align_format)
    #             worksheet.write(row, 18, arrear_ot_hour, center_align_format)
    #             worksheet.write(row, 19, arrear_ot + arrear_other[0], center_align_format)
    #             worksheet.write(row, 20, allowance, center_align_format)  # allowance
    #             worksheet.write(row, 21, salary_pay, center_align_format)  # salary pay
    #             worksheet.write(row, 22, advance_deduction[0], center_align_format)  # advance_deduction
    #             worksheet.write(row, 23, tds_deduction[0], center_align_format)  # tds_deduction
    #             worksheet.write(row, 24, lunch_deduction, center_align_format)  # lunch deduction
    #             worksheet.write(row, 25, total_deduction, center_align_format)  # total_deduction
    #             worksheet.write(row, 26, net_salary, center_align_format)  # net salary
    #             worksheet.write(row, 27, "          ", center_align_format)  # Signature
    #
    #             # Populate other data for this employee
    #             emp_data = {
    #                 "name": employee,
    #                 "designation": designation,
    #                 "job_grade": job_grade,
    #                 "join_date": join_date_formatted,
    #                 "payable_days": round(payable_days, 2),
    #                 "basic_salary": basic_salary,
    #                 "house_rent": house_rent,
    #                 "medical": medical,
    #                 "transport": transport_allowance,
    #                 "food_allow": food_allow,
    #                 "gross_salary": gross[0],
    #                 "attendance_bonus": attendance_bonus,
    #                 "total_gross": total_gross,
    #                 "absent_late_deduct": absent_deduction,
    #                 "attendance_salary": attendance_salary,
    #                 "increment_arrear": arrear[0],
    #                 "ot_hour_rate": ot_hour_rate,
    #                 "arrear_ot_hour": arrear_ot_hour,
    #                 "ot": arrear_ot + arrear_other[0],
    #                 "allowance": allowance,
    #                 "salary_pay": salary_pay,
    #                 "advance": advance_deduction[0],
    #                 "tds": tds_deduction[0],
    #                 "lunch_contribution": lunch_deduction,
    #                 "total_deduction": total_deduction,
    #                 "consolidated": net_salary,
    #                 "salary_month": self.date_from,
    #                 "company": self.company,
    #             }
    #             emp_salary.append(emp_data)
    #
    #             # Increment the row for the next employee.
    #             row += 1
    #
    #             # =========== department wise sum for each item ================
    #             department_consolidated_sum += net_salary
    #             total_basic_of_department += basic_salary
    #             total_hrent_of_department += house_rent
    #             total_medical_of_department += medical
    #             total_transport_of_department += transport_allowance
    #             total_food_allow_of_department += food_allow
    #             total_gross_of_department += gross[0]
    #             total_attendance_bonus_of_department += attendance_bonus
    #             total_total_gross_of_department += total_gross
    #             total_absent_of_department += absent_deduction
    #             total_attendance_salary_of_department += attendance_salary
    #             total_inc_arrear_of_department += arrear[0]
    #             total_ot_of_department += arrear_ot + arrear_other[0]
    #             total_allowance_of_department += allowance
    #             total_salarypay_of_department += salary_pay
    #             total_advance_of_department += advance_deduction[0]
    #             total_tds_of_department += tds_deduction[0]
    #             total_lunch_of_department += lunch_deduction
    #             total_latededuct_of_department += late_deduction_salary
    #             total_deduction_of_department += total_deduction
    #
    #         # =========== department wise sum for each item ================
    #         department_sum = {
    #             'department_name': department_name,
    #             'total_basic': total_basic_of_department,
    #             'total_hrent': total_hrent_of_department,
    #             'total_medical': total_medical_of_department,
    #             'total_transport': total_transport_of_department,
    #             'total_food_allow': total_food_allow_of_department,
    #             'total_gross': total_gross_of_department,
    #             'attendance_bonus': total_attendance_bonus_of_department,
    #             'total_total_gross': total_total_gross_of_department,
    #             'total_absent': total_absent_of_department,
    #             'total_attendance_salary': total_attendance_salary_of_department,
    #             'total_inc_arrear': total_inc_arrear_of_department,
    #             'total_ot': total_ot_of_department,
    #             'total_allowance': total_allowance_of_department,
    #             'total_salarypay': total_salarypay_of_department,
    #             'total_advance': total_advance_of_department,
    #             'total_tds': total_tds_of_department,
    #             'total_lunch': total_lunch_of_department,
    #             'total_latededuct': total_latededuct_of_department,
    #             'total_deduction': total_deduction_of_department,
    #             'department_consolidated_sum': department_consolidated_sum,
    #         }
    #         department_data_list.append(department_sum)
    #
    #         # Write department name in a row.
    #         sub_total_department = f"Sub-Total {department_name}"
    #         worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
    #         # department name row
    #         worksheet.merge_range(row, 1, row, num_columns - 22, sub_total_department)
    #         # ============ Write the department wise sum for each item =========================
    #         worksheet.write(row, num_columns - 22, total_basic_of_department, right_align_format)
    #         grand_basic += total_basic_of_department
    #         worksheet.write(row, num_columns - 21, total_hrent_of_department, right_align_format)
    #         grand_hrent += total_hrent_of_department
    #         worksheet.write(row, num_columns - 20, total_medical_of_department, right_align_format)
    #         grand_medical += total_medical_of_department
    #         worksheet.write(row, num_columns - 19, total_transport_of_department, right_align_format)
    #         grand_transport += total_transport_of_department
    #         worksheet.write(row, num_columns - 18, total_food_allow_of_department, right_align_format)
    #         grand_food_allow += total_food_allow_of_department
    #         worksheet.write(row, num_columns - 17, total_gross_of_department, right_align_format)
    #         grand_gross += total_gross_of_department
    #         worksheet.write(row, num_columns - 16, total_attendance_bonus_of_department, right_align_format)
    #         grand_attendance_bonus += total_attendance_bonus_of_department
    #         worksheet.write(row, num_columns - 15, total_total_gross_of_department, right_align_format)
    #         grand_total_gross += total_total_gross_of_department
    #         worksheet.write(row, num_columns - 14, total_absent_of_department, right_align_format)
    #         grand_absent += total_absent_of_department
    #         worksheet.write(row, num_columns - 13, total_attendance_salary_of_department, right_align_format)
    #         grand_attendance_salary += total_attendance_salary_of_department
    #         worksheet.write(row, num_columns - 12, total_inc_arrear_of_department, right_align_format)
    #         grand_inc_arrear += total_inc_arrear_of_department
    #         worksheet.write(row, num_columns - 9, total_ot_of_department, right_align_format)
    #         grand_ot += total_ot_of_department
    #         worksheet.write(row, num_columns - 8, total_allowance_of_department, right_align_format)
    #         grand_allowance += total_allowance_of_department
    #         worksheet.write(row, num_columns - 7, total_salarypay_of_department, right_align_format)
    #         grand_salarypay += total_salarypay_of_department
    #         worksheet.write(row, num_columns - 6, total_advance_of_department, right_align_format)
    #         grand_advance += total_advance_of_department
    #         worksheet.write(row, num_columns - 5, total_tds_of_department, right_align_format)
    #         grand_tds += total_tds_of_department
    #         worksheet.write(row, num_columns - 4, total_lunch_of_department, right_align_format)
    #         grand_lunch += total_lunch_of_department
    #         worksheet.write(row, num_columns - 3, total_deduction_of_department, right_align_format)
    #         grand_deduction += total_deduction_of_department
    #         worksheet.write(row, num_columns - 2, department_consolidated_sum, right_align_format)
    #         grand_consolidated_sum += department_consolidated_sum
    #         row += 1
    #
    #     print("data list -------------------", department_data_list)
    #
    #     # signature start
    #     last_data_row = row
    #     signature_row = last_data_row + 1
    #     signature = f"       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
    #     worksheet.merge_range(signature_row, 0, signature_row + 3, 22, signature, )
    #     # signature end
    #
    #     grand_total = f"Grand-Total {company_name}"
    #     # grand total row
    #     worksheet.merge_range(row, 0, row, num_columns - 20, grand_total)
    #     # ===============grand total of all department sum for each iteam
    #     worksheet.write(row, num_columns - 20, grand_basic, right_align_format)
    #     worksheet.write(row, num_columns - 19, grand_hrent, right_align_format)
    #     worksheet.write(row, num_columns - 18, grand_medical, right_align_format)
    #     worksheet.write(row, num_columns - 17, grand_transport, right_align_format)
    #     worksheet.write(row, num_columns - 16, grand_food_allow, right_align_format)
    #     worksheet.write(row, num_columns - 15, grand_gross, right_align_format)
    #     worksheet.write(row, num_columns - 14, grand_attendance_bonus, right_align_format)
    #     worksheet.write(row, num_columns - 13, grand_total_gross, right_align_format)
    #     worksheet.write(row, num_columns - 12, grand_absent, right_align_format)
    #     worksheet.write(row, num_columns - 11, grand_attendance_salary, right_align_format)
    #     worksheet.write(row, num_columns - 10, grand_inc_arrear, right_align_format)
    #     worksheet.write(row, num_columns - 9, grand_ot, right_align_format)
    #     worksheet.write(row, num_columns - 8, grand_allowance, right_align_format)
    #     worksheet.write(row, num_columns - 7, grand_salarypay, right_align_format)
    #     worksheet.write(row, num_columns - 6, grand_advance, right_align_format)
    #     worksheet.write(row, num_columns - 5, grand_tds, right_align_format)
    #     worksheet.write(row, num_columns - 4, grand_lunch, right_align_format)
    #     worksheet.write(row, num_columns - 3, grand_deduction, right_align_format)
    #     worksheet.write(row, num_columns - 2, grand_consolidated_sum, right_align_format)
    #
    #     # Iterate through department_data_list and write data to the second sheet=============.
    #     # this is sheet 2 for salary top sheet depart wise sum ------------------
    #     # Grand total of Summary sheet
    #     grand_total_emp = 0
    #     grand_total_gross = 0
    #     grand_total_absent = 0
    #     grand_total_attendance_salary = 0
    #     grand_total_inc_arrear = 0
    #     grand_total_arrear_salary = 0
    #     grand_total_other = 0
    #     grand_total_total_salary = 0
    #     grand_total_advance = 0
    #     grand_total_tds = 0
    #     grand_total_lunch = 0
    #     grand_total_net_pay = 0
    #     sl_number = 1  # Initialize sl_number
    #     for row, data in enumerate(department_data_list, start=5):
    #         if isinstance(data, dict):
    #             department_name = data['department_name']
    #             department_employees_count = self.env['hr.employee'].search_count([
    #                 ('company_id', '=', self.company.id),
    #                 ('department_id.name', '=', department_name),
    #                 ('contract_id.state', '=', 'open'),
    #                 ('contract_id.cost_center', '=', self.company.id)
    #             ])
    #             # For dictionaries, write the values to the sheet.
    #             worksheet2.write(row, 0, sl_number, center_align_format)  # Write dynamic sl_number
    #             worksheet2.write(row, 1, data['department_name'], center_align_format)  # Particulars
    #             worksheet2.write(row, 2, department_employees_count, center_align_format)  # No of Human Resources
    #             worksheet2.write(row, 3, data['total_gross'], center_align_format)  # Gross Salary
    #             worksheet2.write(row, 4, data['total_absent'], center_align_format)  # Absent/Late Dedct
    #             worksheet2.write(row, 5, data['total_attendance_salary'], center_align_format)  # Attendance Salary
    #             worksheet2.write(row, 6, data['total_inc_arrear'], center_align_format)  # Inc Arrear
    #             worksheet2.write(row, 7, data['total_ot'], center_align_format)  # Arrear Salary
    #             worksheet2.write(row, 8, data['total_allowance'], center_align_format)  # Other Allowance
    #             worksheet2.write(row, 9, data['total_salarypay'], center_align_format)  # Total Salary
    #             worksheet2.write(row, 10, data['total_advance'], center_align_format)  # Advance/Shortage Deduct
    #             worksheet2.write(row, 11, data['total_tds'], center_align_format)  # TDS
    #             worksheet2.write(row, 12, data['total_lunch'], center_align_format)  # Lunch Contr
    #             worksheet2.write(row, 13, data['department_consolidated_sum'], center_align_format)  # Net pay
    #             sl_number += 1  # Increment sl_number
    #             grand_total_emp += department_employees_count
    #             grand_total_gross += data['total_gross']
    #             grand_total_absent += data['total_absent']
    #             grand_total_attendance_salary += data['total_attendance_salary']
    #             grand_total_inc_arrear += data['total_inc_arrear']
    #             grand_total_arrear_salary += data['total_ot']
    #             grand_total_other += data['total_allowance']
    #             grand_total_total_salary += data['total_salarypay']
    #             grand_total_advance += data['total_advance']
    #             grand_total_tds += data['total_tds']
    #             grand_total_lunch += data['total_lunch']
    #             grand_total_net_pay += data['department_consolidated_sum']
    #
    #     last_data_row = row
    #     worksheet2.write(last_data_row + 1, 1, "Grand Total",
    #                      center_align_format)  # Assuming the column index for department_name is 1
    #     worksheet2.write(last_data_row + 1, 2, grand_total_emp, center_align_format)
    #     worksheet2.write(last_data_row + 1, 3, grand_total_gross, center_align_format)
    #     worksheet2.write(last_data_row + 1, 4, grand_total_absent, center_align_format)
    #     worksheet2.write(last_data_row + 1, 5, grand_total_attendance_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 6, grand_total_inc_arrear, center_align_format)
    #     worksheet2.write(last_data_row + 1, 7, grand_total_arrear_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 8, grand_total_other, center_align_format)
    #     worksheet2.write(last_data_row + 1, 9, grand_total_total_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 10, grand_total_advance, center_align_format)
    #     worksheet2.write(last_data_row + 1, 11, grand_total_tds, center_align_format)
    #     worksheet2.write(last_data_row + 1, 12, grand_total_lunch, center_align_format)
    #     worksheet2.write(last_data_row + 1, 13, grand_total_net_pay, center_align_format)
    #     signature_row = last_data_row + 2
    #     signature = f"       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
    #     worksheet2.merge_range(signature_row, 0, signature_row + 3, 13, signature)
    #     # this is sheet 2 for salary top sheet depart wise sum end ----------------
    #
    #     # Close the workbook when done
    #     print("salary data", emp_salary)
    #     workbook.close()
    #     # Save the Excel workbook as a binary field in the model.
    #     report_data = output.getvalue()
    #     output.close()
    #     excel_file = base64.b64encode(report_data)
    #     self.excel_file = excel_file
    #     self.file_name = f"{self.company.name.replace(' ', '_')}_salary_sheet_report.xlsx"  # You can change the file name as desired.
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'factory.salary.sheet.report.wizard',
    #         'target': 'new',
    #         'res_id': self.id,
    #         'emp_salary': emp_salary
    #     }

    ### normal bacis perfect code

    def salary_sheet_report_generate(self):
        # Create a new Excel workbook and add a worksheet.
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet()
        # Create a new worksheet for the second table
        worksheet2 = workbook.add_worksheet()
        headers2 = ["sl", "Particulars", "No of Human Resources", "Gross Salary", "Absent/Late Dedct",
                    "Attendance Salary", "Inc Arrear",
                    "Arrear Salary", "Other Allowance", "Total Salary", "Advance/Shortage Deduct", "TDS",
                    "Lunch Contr.", "Net pay"]
        header_format2 = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
        for col, header in enumerate(headers2):
            worksheet2.write(4, col, header, header_format2)
        # Define the headers for the table.
        headers = [
            "SL", "Id", "Name", "Designation","Grade","Section","Line", "Join Date","Payable days","CL","SL","EL",
            "Basic", "H Rent", "Medical", "Conveyance", "Food Allow", "Gross", "Attend Bonus", "Total Gross",
            "Absent/Late", "Attend salary", "Inc Arrear", "OT Rate", "OT Hour", "OT", "Allowance", "Salary Pay",
            "Advance", "TDS", "Lunch Cont.", "Stamp Deduct","Total Deduct", "Net Pay", "Remarks"
        ]
        # Create a cell format for center-aligning text.
        header_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
        header_format.set_font_size(8)
        center_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
        center_align_format.set_font_size(9)
        left_align_format = workbook.add_format({'align': 'left', 'valign': 'vcenter'})
        left_align_format.set_font_size(9)
        right_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
        right_align_format.set_font_size(9)
        report_title = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
        num_columns = len(headers)

        print("<<<<<<<<<<<<<<<<<<<<>>>>>>>>>>>>>>>>>",num_columns)
        signature_format = xlwt.easyxf('font:height 200;align: horiz center; font:bold 1')
        signature_format.alignment.vert = xlwt.Alignment.VERT_BOTTOM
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
        worksheet2.merge_range('A1:N1', company_name, report_title)
        worksheet.merge_range('A2:W2', company_address, center_align_format)  # Merge 8 columns for the company address.
        worksheet2.merge_range('A2:N2', company_address, center_align_format)
        worksheet2.merge_range('A3:N3', f'Salary Summary Sheet', center_align_format)
        worksheet.merge_range('A3:W3', f'Salary for the month of: {month}-{year} ',
                              center_align_format)  # Merge 8 columns for the report name.
        worksheet2.merge_range('A4:N4', f'Salary for the month of: {month}-{year} ', center_align_format)
        # Merge the "Serial Number" row with the row below it.
        worksheet.merge_range('A4:A5', 'SL', center_align_format)
        worksheet.merge_range('B4:B5', 'ID', center_align_format)
        worksheet.merge_range('C4:C5', 'Name', center_align_format)
        worksheet.merge_range('D4:D5', 'Designation', center_align_format)
        worksheet.merge_range('E4:E5', 'Grade', center_align_format)
        worksheet.merge_range('F4:F5', 'Section', center_align_format)
        worksheet.merge_range('G4:G5', 'Line', center_align_format)
        worksheet.merge_range('H4:H5', 'Join Date', center_align_format)
        worksheet.merge_range('I4:I5', 'Payable days', center_align_format)
        worksheet.merge_range('J4:J5', 'CL', center_align_format)
        worksheet.merge_range('K4:K5', 'SL', center_align_format)
        worksheet.merge_range('L4:L5', 'EL', center_align_format)
        worksheet.merge_range('M4:AA4', 'Payable', center_align_format)
        worksheet.merge_range('AB4:AB5', 'Salary Pay', center_align_format)
        worksheet.merge_range('AC4:AG4', 'Deduction', center_align_format)
        # worksheet.merge_range('AC4:AC4', 'Stamp Deduct', center_align_format)
        worksheet.merge_range('AH4:AH5', 'Net Pay', center_align_format)
        worksheet.merge_range('AI4:AI5', 'Remarks', center_align_format)
        active_employee = self.env['hr.employee'].search([('contract_ids.state', '=', 'open'),
                                                          ('contract_ids.cost_center', '=', self.company.id)
                                                          ])
        # Group payslips by company and department.
        employees_data = {}
        for employee in active_employee:
            department = employee.department_id
            if not department:
                continue  # Skip payslips without a department
            if department not in employees_data:
                employees_data[department] = []
            employees_data[department].append(employee)
        print("payslips_by_company", employees_data)
        sorted_departments = sorted(employees_data.keys(), key=lambda x: x.department_priority)
        row = 4  # Start writing data from row 6 (0-based index).
        total_days = self.calculate_total_days(self.date_from, self.date_to)
        print("total_days: ", total_days)
        # we get  payable days data from attendance.details model
        attendance_details = self.env['attendance.details'].search(
            [('employee_id', 'in', [employee.employee_id_serial for employee in active_employee]),
             ('date_from', '>=', self.date_from),
             ('date_to', '<=', self.date_to)
             ])
        attendance_details_dict = {record.employee_id: record for record in attendance_details}
        print("attendance_details_dict ", attendance_details_dict)
        # ============= grand total for each item ======================
        emp_salary = []
        grand_consolidated_sum = 0
        grand_basic = 0
        grand_hrent = 0
        grand_medical = 0
        grand_transport = 0
        grand_food_allow = 0
        grand_others = 0
        grand_gross = 0
        grand_attendance_bonus = 0
        grand_total_gross = 0
        grand_absent = 0
        grand_attendance_salary = 0
        grand_inc_arrear = 0
        grand_ot = 0
        grand_allowance = 0
        grand_salarypay = 0
        grand_advance = 0
        grand_tds = 0
        grand_lunch = 0
        grand_latededuct = 0
        grand_stamp_deduction = 0
        grand_deduction = 0
        department_data_list = []
        for department in sorted_departments:
            department_employees = employees_data[department]
            # Fetch department name.
            department_name = department.name
            # =========Initialize a variable to store department wise sum for each item ==========
            department_consolidated_sum = 0
            total_basic_of_department = 0
            total_hrent_of_department = 0
            total_medical_of_department = 0
            total_transport_of_department = 0
            total_food_allow_of_department = 0
            total_others_of_department = 0
            total_gross_of_department = 0
            total_attendance_bonus_of_department = 0
            total_total_gross_of_department = 0
            total_absent_of_department = 0
            total_attendance_salary_of_department = 0
            total_inc_arrear_of_department = 0
            total_ot_of_department = 0
            total_allowance_of_department = 0
            total_salarypay_of_department = 0
            total_advance_of_department = 0
            total_tds_of_department = 0
            total_lunch_of_department = 0
            total_latededuct_of_department = 0
            total_deduction_of_department = 0

            row += 1
            # emp_salary = []
            for employee in department_employees:
                arrear_ot = 0
                arrear_ot_hour = self.calculate_total_ot_hours(employee, self.date_from, self.date_to)
                if arrear_ot_hour > 0:
                    arrear_ot = math.ceil(employee.ot_hour_rate * arrear_ot_hour)
                ot_hour_rate = employee.ot_hour_rate
                attendance_detail = attendance_details_dict.get(employee.employee_id_serial)
                print("attendance_detail ------------", attendance_detail)
                if attendance_detail:
                    payable_days = attendance_detail.payable_days
                    absent_days = attendance_detail.absent_days
                    total_leave_days = attendance_detail.total_leave_days
                    total_casual_leave = attendance_detail.casual_leave_hour/9
                    total_sick_leave = attendance_detail.medical_leave_hour/9
                    total_earn_leave = 0
                    total_late_days = attendance_detail.late_days
                    total_public_holiday = attendance_detail.festival_days
                    weekend_days = attendance_detail.weekend
                    total_present = attendance_detail.total_working_day
                else:
                    payable_days = 0
                    total_casual_leave = 0
                    total_sick_leave = 0
                    total_earn_leave = 0
                    absent_days = 0
                    total_leave_days = 0
                    total_late_days = 0
                    total_public_holiday = 0
                    weekend_days = 0
                    total_present = 0
                absent_late_days = total_days - payable_days
                # Fetch employee related data.
                employee = employee
                payroll_component = self.get_payroll_components(employee)
                employee_name = employee.name
                job_grade = employee.job_grade.id
                employee_grade = employee.job_grade.name
                employee_section_id = employee.section_id.name
                employee_line_id = employee.line_id.name
                employee_id = employee.employee_id_serial or False
                join_date = employee.initial_employment_date
                if employee.initial_employment_date:
                    join_date = employee.initial_employment_date
                    join_date_formatted = join_date.strftime('%d-%m-%Y')
                else:
                    join_date_formatted = None
                designation = employee.job_title
                # total_late_days = attendance_detail.late_days
                deduction_day = total_late_days // 3
                basic_salary = payroll_component['basic']
                house_rent = payroll_component['house_rent']
                medical = payroll_component['medical']
                transport_allowance = payroll_component['transport_allowance']
                food_allow = payroll_component['food_allowance']
                gross = employee.contract_id.wage,
                # attendance_bonus = 500 if total_late_days == 0 else 0
                # Update attendance bonus logic

                if self.company.id == 34:

                    if absent_days == 1 or total_leave_days == 1 or total_late_days == 1:
                        attendance_bonus = 250
                    elif absent_days > 1 or total_leave_days > 1 or total_late_days > 1 or payable_days == 0:
                        attendance_bonus = 0
                    else:
                        attendance_bonus = 500
                else:

                    if absent_days > 0 or total_leave_days > 3 or total_late_days > 2 or payable_days == 0:
                        attendance_bonus = 0
                    else:
                        attendance_bonus = 500  

                 ##prevoius logic
                # if absent_days > 0 or total_leave_days > 3 or total_late_days > 2:
                #     attendance_bonus = 0
                # else:
                #     attendance_bonus = 0
                total_gross = gross[0] + attendance_bonus
                daily_salary = gross[0] / total_days
                # total_public_holiday = attendance_detail.festival_days
                total_leave = self.total_leave(employee)
                # weekend_days = attendance_detail.weekend
                # total_present = attendance_detail.total_working_day
                total_present = int(total_present)
                total_payable_days = total_present + total_public_holiday + total_leave + weekend_days
                total_payable_days = round(total_payable_days, 2)
                if total_late_days > 3:
                    deduct_day = total_late_days // 3
                    total_payable_days = total_payable_days - deduct_day
                if total_payable_days > total_days:
                    total_payable_days = total_days
                attendance_salary = round(payable_days * daily_salary),
                arrear = employee.contract_id.arrear,
                arrear_other = employee.contract_id.arrear_ot,
                total_allowances = employee.contract_id.allowance,
                allowance = round((total_allowances[0] / total_days) * payable_days)
                # salary_pay = round(attendance_salary[0] + arrear[0] + arrear_ot + allowance + attendance_bonus)
                advance_deduction = employee.contract_id.advance,
                late_deduction_salary = round(deduction_day * daily_salary)
                # absent_days = max(0, total_days - total_present - total_leave - weekend_days - total_public_holiday)
                # কোম্পানি আইডি ৩৪ এর জন্য স্পেশাল লজিক
                absent_deduction = 0
                absent_daily_salary = basic_salary / 30
                if self.company.id == 34:
                    # Company 34 এর জন্য লজিক
                    if absent_late_days > 0:
                        absent_deduction = round(absent_late_days * absent_daily_salary)
                    else:
                        absent_deduction = 0
                else:
                    # অন্যান্য সব কোম্পানির জন্য লজিক
                    if absent_late_days <= 5:
                        if join_date and join_date < self.date_from:
                            absent_deduction = round(absent_late_days * (basic_salary / total_days))
                        else:
                            absent_deduction = round(absent_late_days * daily_salary)
                    else:
                        # যদি absent_late_days 5 এর বেশি হয়, তাহলে কোনো কাটতি হবে না অথবা আপনার প্রয়োজন অনুযায়ী সেট করুন
                        absent_deduction = 0  # অথবা অন্য কোনো লজিক





                # if absent_late_days <= 5:
                #     if join_date < self.date_from:
                #         absent_deduction = round(absent_late_days * (basic_salary / total_days))
                #     else:
                #         absent_deduction = round(absent_late_days * daily_salary)
                # if absent_late_days > 5:
                #     absent_deduction = round(absent_late_days * daily_salary)
                # absent_deduction = round(absent_late_days * daily_salary)
                salary_pay = round(total_gross + arrear[0] + arrear_ot + arrear_other[0] + allowance - absent_deduction)
                tds_deduction = employee.contract_id.tds_amount,
                stamp_deduct = employee.contract_id.stamp_deduct,
                other_deduction = 0
                lunch_deduction = self.get_employee_meal_cost(employee_id, self.date_from, self.date_to)
                # lunch_deduction =
                total_deduction = lunch_deduction + tds_deduction[0] + other_deduction + advance_deduction[0] + stamp_deduct[0]
                net_salary = round(max(salary_pay - total_deduction, 0))
                # Populate data in the worksheet row for the current employee.
                worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
                worksheet.write(row, 1, employee_id, center_align_format)  # Employee Id
                worksheet.write(row, 2, employee_name, left_align_format)  # Employee Name
                worksheet.write(row, 3, designation, left_align_format)  # Designation
                worksheet.write(row, 4, employee_grade, left_align_format)  # Designation
                worksheet.write(row, 5, employee_section_id, left_align_format)  # Designation
                worksheet.write(row, 6, employee_line_id, left_align_format)  # Designation
                worksheet.write(row, 7, join_date_formatted, center_align_format)  # Join Date
                worksheet.write(row, 8, "{:.2f}".format(payable_days), center_align_format)  # earned_day
                worksheet.write(row, 9, total_casual_leave, center_align_format)  # Join Date
                worksheet.write(row, 10, total_sick_leave, center_align_format)  # Join Date
                worksheet.write(row, 11,total_earn_leave, center_align_format)  # Join Date
                # worksheet.write(row, 5, total_payable_days, center_align_format)  # earned_day
                worksheet.write(row, 12, basic_salary, center_align_format)  # basic_salary
                worksheet.write(row, 13, house_rent, center_align_format)  # house rent
                worksheet.write(row, 14, medical, center_align_format)  # medical
                worksheet.write(row, 15, transport_allowance, center_align_format)  # conveyance
                worksheet.write(row, 16, food_allow, center_align_format)  # conveyance
                worksheet.write(row, 17, gross[0], center_align_format)  # GROSS
                worksheet.write(row, 18, attendance_bonus, center_align_format)
                worksheet.write(row, 19, total_gross, center_align_format)
                worksheet.write(row, 20, absent_deduction, center_align_format)  # total_absent
                worksheet.write(row, 21, attendance_salary[0], center_align_format)  # total_income
                worksheet.write(row, 22, arrear[0], center_align_format)  # increment arrear
                worksheet.write(row, 23, ot_hour_rate, center_align_format)
                worksheet.write(row, 24, arrear_ot_hour, center_align_format)
                worksheet.write(row, 25, arrear_ot + arrear_other[0], center_align_format)
                worksheet.write(row, 26, allowance, center_align_format)  # increment arrear
                worksheet.write(row, 27, salary_pay, center_align_format)  # increment arrear
                worksheet.write(row, 28, advance_deduction[0], center_align_format)  # advance_deduction
                worksheet.write(row, 29, tds_deduction[0], center_align_format)  # stamp_deduction
                worksheet.write(row, 30, lunch_deduction, center_align_format)  # other_deduction
                # worksheet.write(row, 20, late_deduction_salary, center_align_format)  # other_deduction
                worksheet.write(row, 31, stamp_deduct[0], center_align_format)  # stamp_deduct
                worksheet.write(row, 32, total_deduction, center_align_format)  # total_deduction
                worksheet.write(row, 33, net_salary, center_align_format)  # actual_earn_balance
                worksheet.write(row, 34, "          ", center_align_format)  # Signature
                # Populate other data for this employee, such as income details.
                emp_data = {
                    "name": employee,
                    "designation": designation,
                    "job_grade": job_grade,
                    "employee_grade": employee_grade,
                    "employee_section_id": employee_section_id,
                    "employee_line_id": employee_line_id,
                    "join_date": join_date_formatted,
                    "total_casual_leave": total_casual_leave,
                    "total_sick_leave": total_sick_leave,
                    "total_earn_leave": total_earn_leave,
                    "payable_days": round(payable_days, 2),
                    "basic_salary": basic_salary,
                    "house_rent": house_rent,
                    "medical": medical,
                    "transport": transport_allowance,
                    "food_allow": food_allow,
                    "gross_salary": gross[0],
                    "attendance_bonus": attendance_bonus,
                    "total_gross": total_gross,
                    "absent_late_deduct": absent_deduction,
                    "attendance_salary": attendance_salary[0],
                    "increment_arrear": arrear[0],
                    "ot_hour_rate": ot_hour_rate,
                    "arrear_ot_hour": arrear_ot_hour,
                    "ot": arrear_ot + arrear_other[0],
                    "allowance": allowance,
                    "salary_pay": salary_pay,
                    "advance": advance_deduction[0],
                    "tds": tds_deduction[0],
                    "lunch_contribution": lunch_deduction,
                    "stamp_deduct": stamp_deduct,
                    "total_deduction": total_deduction,
                    "consolidated": net_salary,
                    "salary_month": self.date_from,
                    "company": self.company,
                }
                emp_salary.append(emp_data)
                # Increment the row for the next employee.
                row += 1
                # =========== department wise sum for each item ================
                department_consolidated_sum += net_salary
                total_basic_of_department += basic_salary
                total_hrent_of_department += house_rent
                total_medical_of_department += medical
                total_transport_of_department += transport_allowance
                total_food_allow_of_department += food_allow
                total_gross_of_department += gross[0]
                total_attendance_bonus_of_department += attendance_bonus
                total_total_gross_of_department += total_gross
                total_absent_of_department += absent_deduction
                total_attendance_salary_of_department += attendance_salary[0]
                total_inc_arrear_of_department += arrear[0]
                total_ot_of_department += arrear_ot + arrear_other[0]
                total_allowance_of_department += allowance
                total_salarypay_of_department += salary_pay
                total_advance_of_department += advance_deduction[0]
                total_tds_of_department += tds_deduction[0]
                total_lunch_of_department += lunch_deduction
                total_latededuct_of_department += late_deduction_salary
                total_deduction_of_department += total_deduction
            # =========== department wise sum for each item ================
            department_sum = {
                'department_name': department_name,
                'total_basic': total_basic_of_department,
                'total_hrent': total_hrent_of_department,
                'total_medical': total_medical_of_department,
                'total_transport': total_transport_of_department,
                'total_food_allow': total_food_allow_of_department,
                'total_gross': total_gross_of_department,
                'attendance_bonus': total_attendance_bonus_of_department,
                'total_total_gross': total_total_gross_of_department,
                'total_absent': total_absent_of_department,
                'total_attendance_salary': total_attendance_salary_of_department,
                'total_inc_arrear': total_inc_arrear_of_department,
                'total_ot': total_ot_of_department,
                'total_allowance': total_allowance_of_department,
                'total_salarypay': total_salarypay_of_department,
                'total_advance': total_advance_of_department,
                'total_tds': total_tds_of_department,
                'total_lunch': total_lunch_of_department,
                'total_latededuct': total_latededuct_of_department,
                'total_deduction': total_deduction_of_department,
                'department_consolidated_sum': department_consolidated_sum,
            }
            department_data_list.append(department_sum)
            # Write department name in a row.
            sub_total_department = f"Sub-Total {department_name}"
            worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
            # department name row
            worksheet.merge_range(row, 1, row, num_columns - 23, sub_total_department)
            # ============ Write the department wise sum for each item =========================
            worksheet.write(row, num_columns - 23, total_basic_of_department, right_align_format)
            grand_basic += total_basic_of_department
            worksheet.write(row, num_columns - 22, total_hrent_of_department, right_align_format)
            grand_hrent += total_hrent_of_department
            worksheet.write(row, num_columns - 21, total_medical_of_department, right_align_format)
            grand_medical += total_medical_of_department
            worksheet.write(row, num_columns - 20, total_transport_of_department, right_align_format)
            grand_transport += total_transport_of_department
            worksheet.write(row, num_columns - 19, total_food_allow_of_department, right_align_format)
            grand_food_allow += total_food_allow_of_department
            worksheet.write(row, num_columns - 18, total_gross_of_department, right_align_format)
            grand_gross += total_gross_of_department
            worksheet.write(row, num_columns - 17, total_attendance_bonus_of_department, right_align_format)
            grand_attendance_bonus += total_attendance_bonus_of_department
            worksheet.write(row, num_columns - 16, total_total_gross_of_department, right_align_format)
            grand_total_gross += total_total_gross_of_department
            worksheet.write(row, num_columns - 15, total_absent_of_department, right_align_format)
            grand_absent += total_absent_of_department
            worksheet.write(row, num_columns - 14, total_attendance_salary_of_department, right_align_format)
            grand_attendance_salary += total_attendance_salary_of_department
            worksheet.write(row, num_columns - 13, total_inc_arrear_of_department, right_align_format)
            grand_inc_arrear += total_inc_arrear_of_department
            worksheet.write(row, num_columns - 10, total_ot_of_department, right_align_format)
            grand_ot += total_ot_of_department
            worksheet.write(row, num_columns - 9, total_allowance_of_department, right_align_format)
            grand_allowance += total_allowance_of_department
            worksheet.write(row, num_columns - 8, total_salarypay_of_department, right_align_format)
            grand_salarypay += total_salarypay_of_department
            worksheet.write(row, num_columns - 7, total_advance_of_department, right_align_format)
            grand_advance += total_advance_of_department
            worksheet.write(row, num_columns - 6, total_tds_of_department, right_align_format)
            grand_tds += total_tds_of_department
            worksheet.write(row, num_columns - 5, total_lunch_of_department, right_align_format)
            grand_lunch += total_lunch_of_department
            # worksheet.write(row, num_columns - 4, total_latededuct_of_department, right_align_format)
            # grand_latededuct += total_latededuct_of_department
            worksheet.write(row, num_columns - 4, total_deduction_of_department, right_align_format)
            grand_stamp_deduction += total_deduction_of_department
            worksheet.write(row, num_columns - 3, total_deduction_of_department, right_align_format)
            grand_deduction += total_deduction_of_department
            worksheet.write(row, num_columns - 2, department_consolidated_sum, right_align_format)
            grand_consolidated_sum += department_consolidated_sum


        row += 1
        print("data list -------------------", department_data_list)
        # signature start
        last_data_row = row
        signature_row = last_data_row + 1
        signature = f"       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
        worksheet.merge_range(signature_row, 0, signature_row + 3, 22, signature, )
        # signature end
        grand_total = f"Grand-Total {company_name}"
        # grand total row
        worksheet.merge_range(row, 0, row, num_columns - 20, grand_total)
        # ===============grand total of all department sum for each iteam
        worksheet.write(row, num_columns - 20, grand_basic, right_align_format)
        worksheet.write(row, num_columns - 19, grand_hrent, right_align_format)
        worksheet.write(row, num_columns - 18, grand_medical, right_align_format)
        worksheet.write(row, num_columns - 17, grand_transport, right_align_format)
        worksheet.write(row, num_columns - 16, grand_food_allow, right_align_format)
        worksheet.write(row, num_columns - 15, grand_gross, right_align_format)
        worksheet.write(row, num_columns - 14, grand_attendance_bonus, right_align_format)
        worksheet.write(row, num_columns - 13, grand_total_gross, right_align_format)
        worksheet.write(row, num_columns - 12, grand_absent, right_align_format)
        worksheet.write(row, num_columns - 11, grand_attendance_salary, right_align_format)
        worksheet.write(row, num_columns - 10, grand_inc_arrear, right_align_format)
        worksheet.write(row, num_columns - 9, grand_ot, right_align_format)
        worksheet.write(row, num_columns - 8, grand_allowance, right_align_format)
        worksheet.write(row, num_columns - 7, grand_salarypay, right_align_format)
        worksheet.write(row, num_columns - 6, grand_advance, right_align_format)
        worksheet.write(row, num_columns - 5, grand_tds, right_align_format)
        worksheet.write(row, num_columns - 4, grand_lunch, right_align_format)
        worksheet.write(row, num_columns - 4, grand_stamp_deduction, right_align_format)
        worksheet.write(row, num_columns - 3, grand_deduction, right_align_format)
        worksheet.write(row, num_columns - 2, grand_consolidated_sum, right_align_format)
        # Iterate through department_data_list and write data to the second sheet=============.
        # this is sheet 2 for salary top sheet depart wise sum ------------------
        # Grand total of Summary sheet
        grand_total_emp = 0
        grand_total_gross = 0
        grand_total_absent = 0
        grand_total_attendance_salary = 0
        grand_total_inc_arrear = 0
        grand_total_arrear_salary = 0
        grand_total_other = 0
        grand_total_total_salary = 0
        grand_total_advance = 0
        grand_total_tds = 0
        grand_total_lunch = 0
        grand_total_net_pay = 0
        sl_number = 1  # Initialize sl_number
        for row, data in enumerate(department_data_list, start=5):
            if isinstance(data, dict):
                department_name = data['department_name']
                department_employees_count = self.env['hr.employee'].search_count([
                    ('company_id', '=', self.company.id),
                    ('department_id.name', '=', department_name),
                    ('contract_id.state', '=', 'open'),
                    ('contract_id.cost_center', '=', self.company.id)
                ])
                # For dictionaries, write the values to the sheet.
                worksheet2.write(row, 0, sl_number, center_align_format)  # Write dynamic sl_number
                worksheet2.write(row, 1, data['department_name'], center_align_format)  # Particulars
                worksheet2.write(row, 2, department_employees_count, center_align_format)  # No of Human Resources
                worksheet2.write(row, 3, data['total_gross'], center_align_format)  # Gross Salary
                worksheet2.write(row, 4, data['total_absent'], center_align_format)  # Absent/Late Dedct
                worksheet2.write(row, 5, data['total_attendance_salary'], center_align_format)  # Attendance Salary
                worksheet2.write(row, 6, data['total_inc_arrear'], center_align_format)  # Inc Arrear
                worksheet2.write(row, 7, data['total_ot'], center_align_format)  # Arrear Salary
                worksheet2.write(row, 8, data['total_allowance'], center_align_format)  # Other Allowance
                worksheet2.write(row, 9, data['total_salarypay'], center_align_format)  # Total Salary
                worksheet2.write(row, 10, data['total_advance'], center_align_format)  # Advance/Shortage Deduct
                worksheet2.write(row, 11, data['total_tds'], center_align_format)  # TDS
                worksheet2.write(row, 12, data['total_lunch'], center_align_format)  # Lunch Contr
                worksheet2.write(row, 13, data['department_consolidated_sum'], center_align_format)  # Net pay
                sl_number += 1  # Increment sl_number
                grand_total_emp += department_employees_count
                grand_total_gross += data['total_gross']
                grand_total_absent += data['total_absent']
                grand_total_attendance_salary += data['total_attendance_salary']
                grand_total_inc_arrear += data['total_inc_arrear']
                grand_total_arrear_salary += data['total_ot']
                grand_total_other += data['total_allowance']
                grand_total_total_salary += data['total_salarypay']
                grand_total_advance += data['total_advance']
                grand_total_tds += data['total_tds']
                grand_total_lunch += data['total_lunch']
                grand_total_net_pay += data['department_consolidated_sum']
        last_data_row = row
        worksheet2.write(last_data_row + 1, 1, "Grand Total",
                         center_align_format)  # Assuming the column index for department_name is 1
        worksheet2.write(last_data_row + 1, 2, grand_total_emp, center_align_format)
        worksheet2.write(last_data_row + 1, 3, grand_total_gross, center_align_format)
        worksheet2.write(last_data_row + 1, 4, grand_total_absent, center_align_format)
        worksheet2.write(last_data_row + 1, 5, grand_total_attendance_salary, center_align_format)
        worksheet2.write(last_data_row + 1, 6, grand_total_inc_arrear, center_align_format)
        worksheet2.write(last_data_row + 1, 7, grand_total_arrear_salary, center_align_format)
        worksheet2.write(last_data_row + 1, 8, grand_total_other, center_align_format)
        worksheet2.write(last_data_row + 1, 9, grand_total_total_salary, center_align_format)
        worksheet2.write(last_data_row + 1, 10, grand_total_advance, center_align_format)
        worksheet2.write(last_data_row + 1, 11, grand_total_tds, center_align_format)
        worksheet2.write(last_data_row + 1, 12, grand_total_lunch, center_align_format)
        worksheet2.write(last_data_row + 1, 13, grand_total_net_pay, center_align_format)
        signature_row = last_data_row + 2
        signature = f"       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
        worksheet2.merge_range(signature_row, 0, signature_row + 3, 13, signature)
        # this is sheet 2 for salary top sheet depart wise sum end ----------------
        # Close the workbook when done
        print("salary data", emp_salary)
        workbook.close()
        # Save the Excel workbook as a binary field in the model.
        report_data = output.getvalue()
        output.close()
        excel_file = base64.b64encode(report_data)
        self.excel_file = excel_file
        self.file_name = f"{self.company.name.replace(' ', '_')}_salary_sheet_report.xlsx"  # You can change the file name as desired.
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'factory.salary.sheet.report.wizard',
            'target': 'new',
            'res_id': self.id,
            'emp_salary': emp_salary
        }

    ##pervious code

    def get_payroll_components(self, employee):
        """
        Get payroll components for an employee based on their job grade and payroll settings.
        """
        # Search for payroll settings based on the employee's job grade
        payroll_setting = self.env['worker.payroll.setting'].search([('job_grade', '=', employee.job_grade.id)], limit=1)
        # Calculate salary components based on payroll settings
        if payroll_setting:
            food_allow = payroll_setting.food_allowance
            transport_allowance = payroll_setting.transport
            medical = payroll_setting.medical
            deduction_value = food_allow + transport_allowance + medical
            basic = round((employee.contract_id.wage - deduction_value) / 1.5)
            house_rent = basic * .5

        else:
            # Default values if no payroll setting is found
            house_rent = 0
            food_allow = 0
            transport_allowance = 0
            medical = 0
            basic = 0
        # Return the calculated components as a dictionary for better structure
        return {
            'house_rent': house_rent,
            'food_allowance': food_allow,
            'transport_allowance': transport_allowance,
            'medical': medical,
            'basic': basic
        }


    ##pervious code

    # def salary_sheet_report_generate(self):
    #     # Create a new Excel workbook and add a worksheet.
    #     output = BytesIO()
    #     workbook = xlsxwriter.Workbook(output)
    #     worksheet = workbook.add_worksheet()
    #     # Create a new worksheet for the second table
    #     worksheet2 = workbook.add_worksheet()
    #     headers2 = ["sl", "Particulars", "No of Human Resources", "Gross Salary", "Absent/Late Dedct",
    #                 "Attendance Salary", "Inc Arrear",
    #                 "Arrear Salary", "Other Allowance", "Total Salary", "Advance/Shortage Deduct", "TDS",
    #                 "Lunch Contr.", "Net pay"]
    #     header_format2 = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     for col, header in enumerate(headers2):
    #         worksheet2.write(4, col, header, header_format2)
    #     # Define the headers for the table.
    #     headers = [
    #         "SL", "Id", "Name", "Designation", "Join Date", "Payable days",
    #         "Basic", "H Rent", "Medical", "Conveyance", "Food Allow", "Gross", "Attend Bonus", "Total Gross",
    #         "Absent/Late", "Attend salary", "Inc Arrear", "OT Rate", "OT Hour", "OT", "Allowance", "Salary Pay",
    #         "Advance", "TDS", "Lunch Cont.", "Total Deduct", "Net Pay", "Remarks"
    #     ]
    #     # Create a cell format for center-aligning text.
    #     header_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     header_format.set_font_size(8)
    #     center_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     center_align_format.set_font_size(9)
    #     left_align_format = workbook.add_format({'align': 'left', 'valign': 'vcenter'})
    #     left_align_format.set_font_size(9)
    #     right_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
    #     right_align_format.set_font_size(9)
    #     report_title = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
    #     num_columns = len(headers)
    #     signature_format = xlwt.easyxf('font:height 200;align: horiz center; font:bold 1')
    #     signature_format.alignment.vert = xlwt.Alignment.VERT_BOTTOM
    #     # Write the headers to the Excel worksheet.
    #     for col, header in enumerate(headers):
    #         worksheet.write(4, col, header, header_format)  # Start writing from row 3 (0-based index).
    #
    #     # Fetch the company data and build the company address.
    #     active_company = self.company
    #     company_name = active_company.name
    #     street = active_company.street
    #     street2 = active_company.street2
    #     city = active_company.city
    #     country = active_company.country_id.name
    #     company_address = f"{street}, {street2}, {city}, {country}"
    #     month, year = self.get_month_and_year(self.date_from)
    #     # Merge the cells for the company name and address.
    #     worksheet.merge_range('A1:W1', company_name, report_title)  # Merge 8 columns for the company name.
    #     worksheet2.merge_range('A1:N1', company_name, report_title)
    #     worksheet.merge_range('A2:W2', company_address, center_align_format)  # Merge 8 columns for the company address.
    #     worksheet2.merge_range('A2:N2', company_address, center_align_format)
    #     worksheet2.merge_range('A3:N3', f'Salary Summary Sheet', center_align_format)
    #     worksheet.merge_range('A3:W3', f'Salary for the month of: {month}-{year} ',
    #                           center_align_format)  # Merge 8 columns for the report name.
    #     worksheet2.merge_range('A4:N4', f'Salary for the month of: {month}-{year} ', center_align_format)
    #     # Merge the "Serial Number" row with the row below it.
    #     worksheet.merge_range('A4:A5', 'SL', center_align_format)
    #     worksheet.merge_range('B4:B5', 'ID', center_align_format)
    #     worksheet.merge_range('C4:C5', 'Name', center_align_format)
    #     worksheet.merge_range('D4:D5', 'Designation', center_align_format)
    #     worksheet.merge_range('E4:E5', 'Join Date', center_align_format)
    #     worksheet.merge_range('F4:F5', 'Payable days', center_align_format)
    #     worksheet.merge_range('G4:U4', 'Payable', center_align_format)
    #     worksheet.merge_range('V4:V5', 'Salary Pay', center_align_format)
    #     worksheet.merge_range('W4:Z4', 'Deduction', center_align_format)
    #     worksheet.merge_range('AA4:AA5', 'Net Pay', center_align_format)
    #     worksheet.merge_range('AB4:AB5', 'Remarks', center_align_format)
    #     active_employee = self.env['hr.employee'].search([('contract_ids.state', '=', 'open'),
    #                                                       ('contract_ids.cost_center', '=', self.company.id)
    #                                                       ])
    #     # Group payslips by company and department.
    #     employees_data = {}
    #     for employee in active_employee:
    #         department = employee.department_id
    #         if not department:
    #             continue  # Skip payslips without a department
    #         if department not in employees_data:
    #             employees_data[department] = []
    #         employees_data[department].append(employee)
    #     print("payslips_by_company", employees_data)
    #     sorted_departments = sorted(employees_data.keys(), key=lambda x: x.department_priority)
    #     row = 4  # Start writing data from row 6 (0-based index).
    #     total_days = self.calculate_total_days(self.date_from, self.date_to)
    #     print("total_days: ", total_days)
    #     # we get  payable days data from attendance.details model
    #     attendance_details = self.env['attendance.details'].search(
    #         [('employee_id', 'in', [employee.employee_id_serial for employee in active_employee]),
    #          ('date_from', '>=', self.date_from),
    #          ('date_to', '<=', self.date_to)
    #          ])
    #     attendance_details_dict = {record.employee_id: record for record in attendance_details}
    #     print("attendance_details_dict ", attendance_details_dict)
    #     # ============= grand total for each item ======================
    #     emp_salary = []
    #     grand_consolidated_sum = 0
    #     grand_basic = 0
    #     grand_hrent = 0
    #     grand_medical = 0
    #     grand_transport = 0
    #     grand_food_allow = 0
    #     grand_others = 0
    #     grand_gross = 0
    #     grand_attendance_bonus = 0
    #     grand_total_gross = 0
    #     grand_absent = 0
    #     grand_attendance_salary = 0
    #     grand_inc_arrear = 0
    #     grand_ot = 0
    #     grand_allowance = 0
    #     grand_salarypay = 0
    #     grand_advance = 0
    #     grand_tds = 0
    #     grand_lunch = 0
    #     grand_latededuct = 0
    #     grand_deduction = 0
    #     department_data_list = []
    #     for department in sorted_departments:
    #         department_employees = employees_data[department]
    #         # Fetch department name.
    #         department_name = department.name
    #         # =========Initialize a variable to store department wise sum for each item ==========
    #         department_consolidated_sum = 0
    #         total_basic_of_department = 0
    #         total_hrent_of_department = 0
    #         total_medical_of_department = 0
    #         total_transport_of_department = 0
    #         total_food_allow_of_department = 0
    #         total_others_of_department = 0
    #         total_gross_of_department = 0
    #         total_attendance_bonus_of_department = 0
    #         total_total_gross_of_department = 0
    #         total_absent_of_department = 0
    #         total_attendance_salary_of_department = 0
    #         total_inc_arrear_of_department = 0
    #         total_ot_of_department = 0
    #         total_allowance_of_department = 0
    #         total_salarypay_of_department = 0
    #         total_advance_of_department = 0
    #         total_tds_of_department = 0
    #         total_lunch_of_department = 0
    #         total_latededuct_of_department = 0
    #         total_deduction_of_department = 0
    #
    #         row += 1
    #         # emp_salary = []
    #         for employee in department_employees:
    #             arrear_ot = 0
    #             arrear_ot_hour = self.calculate_total_ot_hours(employee, self.date_from, self.date_to)
    #             if arrear_ot_hour > 0:
    #                 arrear_ot = math.ceil(employee.ot_hour_rate * arrear_ot_hour)
    #             ot_hour_rate = employee.ot_hour_rate
    #             attendance_detail = attendance_details_dict.get(employee.employee_id_serial)
    #             print("attendance_detail ------------", attendance_detail)
    #             if attendance_detail:
    #                 payable_days = attendance_detail.payable_days
    #                 absent_days = attendance_detail.absent_days
    #                 total_leave_days = attendance_detail.total_leave_days
    #                 total_late_days = attendance_detail.late_days
    #             else:
    #                 payable_days = 0
    #                 absent_days = 0
    #                 total_leave_days = 0
    #                 total_late_days = 0
    #             absent_late_days = total_days - payable_days
    #             # Fetch employee related data.
    #             employee = employee
    #             payroll_component = self.get_payroll_components(employee)
    #             employee_name = employee.name
    #             job_grade = employee.job_grade.id
    #             employee_id = employee.employee_id_serial or False
    #             join_date = employee.initial_employment_date
    #             if employee.initial_employment_date:
    #                 join_date = employee.initial_employment_date
    #                 join_date_formatted = join_date.strftime('%d-%m-%Y')
    #             else:
    #                 join_date_formatted = None
    #             designation = employee.job_title
    #             total_late_days = attendance_detail.late_days
    #             deduction_day = total_late_days // 3
    #             basic_salary = payroll_component['basic']
    #             house_rent = payroll_component['house_rent']
    #             medical = payroll_component['medical']
    #             transport_allowance = payroll_component['transport_allowance']
    #             food_allow = payroll_component['food_allowance']
    #             gross = employee.contract_id.wage,
    #             # attendance_bonus = 500 if total_late_days == 0 else 0
    #             # Update attendance bonus logic
    #             # কোম্পানি আইডি ৩৪ এর জন্য আলাদা লজিক
    #             if self.company.id == 34:
    #                 # Company ID 34 এর জন্য লজিক
    #                 if absent_days == 1 or total_leave_days == 1 or total_late_days == 1:
    #                     attendance_bonus = 250
    #                 elif absent_days > 1 or total_leave_days > 1 or total_late_days > 1:
    #                     attendance_bonus = 0
    #                 else:
    #                     attendance_bonus = 500
    #             else:
    #                 # অন্যান্য সব কোম্পানির জন্য লজিক
    #                 # আপনার দেওয়া লজিক অনুযায়ী সব সময় 0
    #                 if absent_days > 0 or total_leave_days > 3 or total_late_days > 2:
    #                     attendance_bonus = 0
    #                 else:
    #                     attendance_bonus = 500  # সব সময় 0 ই হবে
    #
    #              ##prevoius logic
    #             # if absent_days > 0 or total_leave_days > 3 or total_late_days > 2:
    #             #     attendance_bonus = 0
    #             # else:
    #             #     attendance_bonus = 0
    #             total_gross = gross[0] + attendance_bonus
    #             daily_salary = gross[0] / total_days
    #             total_public_holiday = attendance_detail.festival_days
    #             total_leave = self.total_leave(employee)
    #             weekend_days = attendance_detail.weekend
    #             total_present = attendance_detail.total_working_day
    #             total_present = int(total_present)
    #             total_payable_days = total_present + total_public_holiday + total_leave + weekend_days
    #             total_payable_days = round(total_payable_days, 2)
    #             if total_late_days > 3:
    #                 deduct_day = total_late_days // 3
    #                 total_payable_days = total_payable_days - deduct_day
    #             if total_payable_days > total_days:
    #                 total_payable_days = total_days
    #             attendance_salary = round(payable_days * daily_salary),
    #             arrear = employee.contract_id.arrear,
    #             arrear_other = employee.contract_id.arrear_ot,
    #             total_allowances = employee.contract_id.allowance,
    #             allowance = round((total_allowances[0] / total_days) * payable_days)
    #             # salary_pay = round(attendance_salary[0] + arrear[0] + arrear_ot + allowance + attendance_bonus)
    #             advance_deduction = employee.contract_id.advance,
    #             late_deduction_salary = round(deduction_day * daily_salary)
    #             # absent_days = max(0, total_days - total_present - total_leave - weekend_days - total_public_holiday)
    #             # কোম্পানি আইডি ৩৪ এর জন্য স্পেশাল লজিক
    #             absent_deduction = 0
    #             absent_daily_salary = basic_salary / 30
    #             if self.company.id == 34:
    #                 # Company 34 এর জন্য লজিক
    #                 if absent_late_days > 0:
    #                     absent_deduction = round(absent_late_days * absent_daily_salary)
    #                 else:
    #                     absent_deduction = 0
    #             else:
    #                 # অন্যান্য সব কোম্পানির জন্য লজিক
    #                 if absent_late_days <= 5:
    #                     if join_date and join_date < self.date_from:
    #                         absent_deduction = round(absent_late_days * (basic_salary / total_days))
    #                     else:
    #                         absent_deduction = round(absent_late_days * daily_salary)
    #                 else:
    #                     # যদি absent_late_days 5 এর বেশি হয়, তাহলে কোনো কাটতি হবে না অথবা আপনার প্রয়োজন অনুযায়ী সেট করুন
    #                     absent_deduction = 0  # অথবা অন্য কোনো লজিক
    #
    #
    #
    #
    #
    #             # if absent_late_days <= 5:
    #             #     if join_date < self.date_from:
    #             #         absent_deduction = round(absent_late_days * (basic_salary / total_days))
    #             #     else:
    #             #         absent_deduction = round(absent_late_days * daily_salary)
    #             # if absent_late_days > 5:
    #             #     absent_deduction = round(absent_late_days * daily_salary)
    #             # absent_deduction = round(absent_late_days * daily_salary)
    #             salary_pay = round(total_gross + arrear[0] + arrear_ot + arrear_other[0] + allowance - absent_deduction)
    #             tds_deduction = employee.contract_id.tds_amount,
    #             other_deduction = 0
    #             lunch_deduction = self.get_employee_meal_cost(employee_id, self.date_from, self.date_to)
    #             # lunch_deduction = employee.contract_id.meal_amount,
    #             total_deduction = lunch_deduction + tds_deduction[0] + other_deduction + advance_deduction[0]
    #             net_salary = round(max(salary_pay - total_deduction, 0))
    #             # Populate data in the worksheet row for the current employee.
    #             worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
    #             worksheet.write(row, 1, employee_id, center_align_format)  # Employee Id
    #             worksheet.write(row, 2, employee_name, left_align_format)  # Employee Name
    #             worksheet.write(row, 3, designation, left_align_format)  # Designation
    #             worksheet.write(row, 4, join_date_formatted, center_align_format)  # Join Date
    #             # worksheet.write(row, 5, total_payable_days, center_align_format)  # earned_day
    #             worksheet.write(row, 5, "{:.2f}".format(payable_days), center_align_format)  # earned_day
    #             worksheet.write(row, 6, basic_salary, center_align_format)  # basic_salary
    #             worksheet.write(row, 7, house_rent, center_align_format)  # house rent
    #             worksheet.write(row, 8, medical, center_align_format)  # medical
    #             worksheet.write(row, 9, transport_allowance, center_align_format)  # conveyance
    #             worksheet.write(row, 10, food_allow, center_align_format)  # conveyance
    #             worksheet.write(row, 11, gross[0], center_align_format)  # GROSS
    #             worksheet.write(row, 12, attendance_bonus, center_align_format)
    #             worksheet.write(row, 13, total_gross, center_align_format)
    #             worksheet.write(row, 14, absent_deduction, center_align_format)  # total_absent
    #             worksheet.write(row, 15, attendance_salary[0], center_align_format)  # total_income
    #             worksheet.write(row, 16, arrear[0], center_align_format)  # increment arrear
    #             worksheet.write(row, 17, ot_hour_rate, center_align_format)
    #             worksheet.write(row, 18, arrear_ot_hour, center_align_format)
    #             worksheet.write(row, 19, arrear_ot + arrear_other[0], center_align_format)
    #             worksheet.write(row, 20, allowance, center_align_format)  # increment arrear
    #             worksheet.write(row, 21, salary_pay, center_align_format)  # increment arrear
    #             worksheet.write(row, 22, advance_deduction[0], center_align_format)  # advance_deduction
    #             worksheet.write(row, 23, tds_deduction[0], center_align_format)  # stamp_deduction
    #             worksheet.write(row, 24, lunch_deduction, center_align_format)  # other_deduction
    #             # worksheet.write(row, 20, late_deduction_salary, center_align_format)  # other_deduction
    #             worksheet.write(row, 25, total_deduction, center_align_format)  # total_deduction
    #             worksheet.write(row, 26, net_salary, center_align_format)  # actual_earn_balance
    #             worksheet.write(row, 27, "          ", center_align_format)  # Signature
    #             # Populate other data for this employee, such as income details.
    #             emp_data = {
    #                 "name": employee,
    #                 "designation": designation,
    #                 "job_grade": job_grade,
    #                 "join_date": join_date_formatted,
    #                 "payable_days": round(payable_days, 2),
    #                 "basic_salary": basic_salary,
    #                 "house_rent": house_rent,
    #                 "medical": medical,
    #                 "transport": transport_allowance,
    #                 "food_allow": food_allow,
    #                 "gross_salary": gross[0],
    #                 "attendance_bonus": attendance_bonus,
    #                 "total_gross": total_gross,
    #                 "absent_late_deduct": absent_deduction,
    #                 "attendance_salary": attendance_salary[0],
    #                 "increment_arrear": arrear[0],
    #                 "ot_hour_rate": ot_hour_rate,
    #                 "arrear_ot_hour": arrear_ot_hour,
    #                 "ot": arrear_ot + arrear_other[0],
    #                 "allowance": allowance,
    #                 "salary_pay": salary_pay,
    #                 "advance": advance_deduction[0],
    #                 "tds": tds_deduction[0],
    #                 "lunch_contribution": lunch_deduction,
    #                 "total_deduction": total_deduction,
    #                 "consolidated": net_salary,
    #                 "salary_month": self.date_from,
    #                 "company": self.company,
    #             }
    #             emp_salary.append(emp_data)
    #             # Increment the row for the next employee.
    #             row += 1
    #             # =========== department wise sum for each item ================
    #             department_consolidated_sum += net_salary
    #             total_basic_of_department += basic_salary
    #             total_hrent_of_department += house_rent
    #             total_medical_of_department += medical
    #             total_transport_of_department += transport_allowance
    #             total_food_allow_of_department += food_allow
    #             total_gross_of_department += gross[0]
    #             total_attendance_bonus_of_department += attendance_bonus
    #             total_total_gross_of_department += total_gross
    #             total_absent_of_department += absent_deduction
    #             total_attendance_salary_of_department += attendance_salary[0]
    #             total_inc_arrear_of_department += arrear[0]
    #             total_ot_of_department += arrear_ot + arrear_other[0]
    #             total_allowance_of_department += allowance
    #             total_salarypay_of_department += salary_pay
    #             total_advance_of_department += advance_deduction[0]
    #             total_tds_of_department += tds_deduction[0]
    #             total_lunch_of_department += lunch_deduction
    #             total_latededuct_of_department += late_deduction_salary
    #             total_deduction_of_department += total_deduction
    #         # =========== department wise sum for each item ================
    #         department_sum = {
    #             'department_name': department_name,
    #             'total_basic': total_basic_of_department,
    #             'total_hrent': total_hrent_of_department,
    #             'total_medical': total_medical_of_department,
    #             'total_transport': total_transport_of_department,
    #             'total_food_allow': total_food_allow_of_department,
    #             'total_gross': total_gross_of_department,
    #             'attendance_bonus': total_attendance_bonus_of_department,
    #             'total_total_gross': total_total_gross_of_department,
    #             'total_absent': total_absent_of_department,
    #             'total_attendance_salary': total_attendance_salary_of_department,
    #             'total_inc_arrear': total_inc_arrear_of_department,
    #             'total_ot': total_ot_of_department,
    #             'total_allowance': total_allowance_of_department,
    #             'total_salarypay': total_salarypay_of_department,
    #             'total_advance': total_advance_of_department,
    #             'total_tds': total_tds_of_department,
    #             'total_lunch': total_lunch_of_department,
    #             'total_latededuct': total_latededuct_of_department,
    #             'total_deduction': total_deduction_of_department,
    #             'department_consolidated_sum': department_consolidated_sum,
    #         }
    #         department_data_list.append(department_sum)
    #         # Write department name in a row.
    #         sub_total_department = f"Sub-Total {department_name}"
    #         worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
    #         # department name row
    #         worksheet.merge_range(row, 1, row, num_columns - 22, sub_total_department)
    #         # ============ Write the department wise sum for each item =========================
    #         worksheet.write(row, num_columns - 22, total_basic_of_department, right_align_format)
    #         grand_basic += total_basic_of_department
    #         worksheet.write(row, num_columns - 21, total_hrent_of_department, right_align_format)
    #         grand_hrent += total_hrent_of_department
    #         worksheet.write(row, num_columns - 20, total_medical_of_department, right_align_format)
    #         grand_medical += total_medical_of_department
    #         worksheet.write(row, num_columns - 19, total_transport_of_department, right_align_format)
    #         grand_transport += total_transport_of_department
    #         worksheet.write(row, num_columns - 18, total_food_allow_of_department, right_align_format)
    #         grand_food_allow += total_food_allow_of_department
    #         worksheet.write(row, num_columns - 17, total_gross_of_department, right_align_format)
    #         grand_gross += total_gross_of_department
    #         worksheet.write(row, num_columns - 16, total_attendance_bonus_of_department, right_align_format)
    #         grand_attendance_bonus += total_attendance_bonus_of_department
    #         worksheet.write(row, num_columns - 15, total_total_gross_of_department, right_align_format)
    #         grand_total_gross += total_total_gross_of_department
    #         worksheet.write(row, num_columns - 14, total_absent_of_department, right_align_format)
    #         grand_absent += total_absent_of_department
    #         worksheet.write(row, num_columns - 13, total_attendance_salary_of_department, right_align_format)
    #         grand_attendance_salary += total_attendance_salary_of_department
    #         worksheet.write(row, num_columns - 12, total_inc_arrear_of_department, right_align_format)
    #         grand_inc_arrear += total_inc_arrear_of_department
    #         worksheet.write(row, num_columns - 9, total_ot_of_department, right_align_format)
    #         grand_ot += total_ot_of_department
    #         worksheet.write(row, num_columns - 8, total_allowance_of_department, right_align_format)
    #         grand_allowance += total_allowance_of_department
    #         worksheet.write(row, num_columns - 7, total_salarypay_of_department, right_align_format)
    #         grand_salarypay += total_salarypay_of_department
    #         worksheet.write(row, num_columns - 6, total_advance_of_department, right_align_format)
    #         grand_advance += total_advance_of_department
    #         worksheet.write(row, num_columns - 5, total_tds_of_department, right_align_format)
    #         grand_tds += total_tds_of_department
    #         worksheet.write(row, num_columns - 4, total_lunch_of_department, right_align_format)
    #         grand_lunch += total_lunch_of_department
    #         # worksheet.write(row, num_columns - 4, total_latededuct_of_department, right_align_format)
    #         # grand_latededuct += total_latededuct_of_department
    #         worksheet.write(row, num_columns - 3, total_deduction_of_department, right_align_format)
    #         grand_deduction += total_deduction_of_department
    #         worksheet.write(row, num_columns - 2, department_consolidated_sum, right_align_format)
    #         grand_consolidated_sum += department_consolidated_sum
    #     row += 1
    #     print("data list -------------------", department_data_list)
    #     # signature start
    #     last_data_row = row
    #     signature_row = last_data_row + 1
    #     signature = f"       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
    #     worksheet.merge_range(signature_row, 0, signature_row + 3, 22, signature, )
    #     # signature end
    #     grand_total = f"Grand-Total {company_name}"
    #     # grand total row
    #     worksheet.merge_range(row, 0, row, num_columns - 20, grand_total)
    #     # ===============grand total of all department sum for each iteam
    #     worksheet.write(row, num_columns - 20, grand_basic, right_align_format)
    #     worksheet.write(row, num_columns - 19, grand_hrent, right_align_format)
    #     worksheet.write(row, num_columns - 18, grand_medical, right_align_format)
    #     worksheet.write(row, num_columns - 17, grand_transport, right_align_format)
    #     worksheet.write(row, num_columns - 16, grand_food_allow, right_align_format)
    #     worksheet.write(row, num_columns - 15, grand_gross, right_align_format)
    #     worksheet.write(row, num_columns - 14, grand_attendance_bonus, right_align_format)
    #     worksheet.write(row, num_columns - 13, grand_total_gross, right_align_format)
    #     worksheet.write(row, num_columns - 12, grand_absent, right_align_format)
    #     worksheet.write(row, num_columns - 11, grand_attendance_salary, right_align_format)
    #     worksheet.write(row, num_columns - 10, grand_inc_arrear, right_align_format)
    #     worksheet.write(row, num_columns - 9, grand_ot, right_align_format)
    #     worksheet.write(row, num_columns - 8, grand_allowance, right_align_format)
    #     worksheet.write(row, num_columns - 7, grand_salarypay, right_align_format)
    #     worksheet.write(row, num_columns - 6, grand_advance, right_align_format)
    #     worksheet.write(row, num_columns - 5, grand_tds, right_align_format)
    #     worksheet.write(row, num_columns - 4, grand_lunch, right_align_format)
    #     # worksheet.write(row, num_columns - 4, grand_latededuct, right_align_format)
    #     worksheet.write(row, num_columns - 3, grand_deduction, right_align_format)
    #     worksheet.write(row, num_columns - 2, grand_consolidated_sum, right_align_format)
    #     # Iterate through department_data_list and write data to the second sheet=============.
    #     # this is sheet 2 for salary top sheet depart wise sum ------------------
    #     # Grand total of Summary sheet
    #     grand_total_emp = 0
    #     grand_total_gross = 0
    #     grand_total_absent = 0
    #     grand_total_attendance_salary = 0
    #     grand_total_inc_arrear = 0
    #     grand_total_arrear_salary = 0
    #     grand_total_other = 0
    #     grand_total_total_salary = 0
    #     grand_total_advance = 0
    #     grand_total_tds = 0
    #     grand_total_lunch = 0
    #     grand_total_net_pay = 0
    #     sl_number = 1  # Initialize sl_number
    #     for row, data in enumerate(department_data_list, start=5):
    #         if isinstance(data, dict):
    #             department_name = data['department_name']
    #             department_employees_count = self.env['hr.employee'].search_count([
    #                 ('company_id', '=', self.company.id),
    #                 ('department_id.name', '=', department_name),
    #                 ('contract_id.state', '=', 'open'),
    #                 ('contract_id.cost_center', '=', self.company.id)
    #             ])
    #             # For dictionaries, write the values to the sheet.
    #             worksheet2.write(row, 0, sl_number, center_align_format)  # Write dynamic sl_number
    #             worksheet2.write(row, 1, data['department_name'], center_align_format)  # Particulars
    #             worksheet2.write(row, 2, department_employees_count, center_align_format)  # No of Human Resources
    #             worksheet2.write(row, 3, data['total_gross'], center_align_format)  # Gross Salary
    #             worksheet2.write(row, 4, data['total_absent'], center_align_format)  # Absent/Late Dedct
    #             worksheet2.write(row, 5, data['total_attendance_salary'], center_align_format)  # Attendance Salary
    #             worksheet2.write(row, 6, data['total_inc_arrear'], center_align_format)  # Inc Arrear
    #             worksheet2.write(row, 7, data['total_ot'], center_align_format)  # Arrear Salary
    #             worksheet2.write(row, 8, data['total_allowance'], center_align_format)  # Other Allowance
    #             worksheet2.write(row, 9, data['total_salarypay'], center_align_format)  # Total Salary
    #             worksheet2.write(row, 10, data['total_advance'], center_align_format)  # Advance/Shortage Deduct
    #             worksheet2.write(row, 11, data['total_tds'], center_align_format)  # TDS
    #             worksheet2.write(row, 12, data['total_lunch'], center_align_format)  # Lunch Contr
    #             worksheet2.write(row, 13, data['department_consolidated_sum'], center_align_format)  # Net pay
    #             sl_number += 1  # Increment sl_number
    #             grand_total_emp += department_employees_count
    #             grand_total_gross += data['total_gross']
    #             grand_total_absent += data['total_absent']
    #             grand_total_attendance_salary += data['total_attendance_salary']
    #             grand_total_inc_arrear += data['total_inc_arrear']
    #             grand_total_arrear_salary += data['total_ot']
    #             grand_total_other += data['total_allowance']
    #             grand_total_total_salary += data['total_salarypay']
    #             grand_total_advance += data['total_advance']
    #             grand_total_tds += data['total_tds']
    #             grand_total_lunch += data['total_lunch']
    #             grand_total_net_pay += data['department_consolidated_sum']
    #     last_data_row = row
    #     worksheet2.write(last_data_row + 1, 1, "Grand Total",
    #                      center_align_format)  # Assuming the column index for department_name is 1
    #     worksheet2.write(last_data_row + 1, 2, grand_total_emp, center_align_format)
    #     worksheet2.write(last_data_row + 1, 3, grand_total_gross, center_align_format)
    #     worksheet2.write(last_data_row + 1, 4, grand_total_absent, center_align_format)
    #     worksheet2.write(last_data_row + 1, 5, grand_total_attendance_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 6, grand_total_inc_arrear, center_align_format)
    #     worksheet2.write(last_data_row + 1, 7, grand_total_arrear_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 8, grand_total_other, center_align_format)
    #     worksheet2.write(last_data_row + 1, 9, grand_total_total_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 10, grand_total_advance, center_align_format)
    #     worksheet2.write(last_data_row + 1, 11, grand_total_tds, center_align_format)
    #     worksheet2.write(last_data_row + 1, 12, grand_total_lunch, center_align_format)
    #     worksheet2.write(last_data_row + 1, 13, grand_total_net_pay, center_align_format)
    #     signature_row = last_data_row + 2
    #     signature = f"       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
    #     worksheet2.merge_range(signature_row, 0, signature_row + 3, 13, signature)
    #     # this is sheet 2 for salary top sheet depart wise sum end ----------------
    #     # Close the workbook when done
    #     print("salary data", emp_salary)
    #     workbook.close()
    #     # Save the Excel workbook as a binary field in the model.
    #     report_data = output.getvalue()
    #     output.close()
    #     excel_file = base64.b64encode(report_data)
    #     self.excel_file = excel_file
    #     self.file_name = f"{self.company.name.replace(' ', '_')}_salary_sheet_report.xlsx"  # You can change the file name as desired.
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'factory.salary.sheet.report.wizard',
    #         'target': 'new',
    #         'res_id': self.id,
    #         'emp_salary': emp_salary
    #     }

    # def salary_sheet_report_generate(self):
    #     # Create a new Excel workbook and add a worksheet.
    #     output = BytesIO()
    #     workbook = xlsxwriter.Workbook(output)
    #     worksheet = workbook.add_worksheet("Salary Details")
    #     worksheet2 = workbook.add_worksheet("Salary Summary")
    #
    #     # Create a new worksheet for the second table
    #     headers2 = ["sl", "Particulars", "No of Human Resources", "Gross Salary", "Absent/Late Dedct",
    #                 "Attendance Salary", "Inc Arrear",
    #                 "Arrear Salary", "Other Allowance", "Total Salary", "Advance/Shortage Deduct", "TDS",
    #                 "Lunch Contr.", "Net pay"]
    #     header_format2 = workbook.add_format({'align': 'center', 'valign': 'vcenter'})
    #     for col, header in enumerate(headers2):
    #         worksheet2.write(4, col, header, header_format2)
    #
    #     # Define the headers for the table.
    #     headers = [
    #         "SL", "Id", "Name", "Designation", "Join Date", "Payable days",
    #         "Basic", "H Rent", "Medical", "Conveyance", "Food Allow", "Gross", "Attend Bonus", "Total Gross",
    #         "Absent/Late", "Attend salary", "Inc Arrear", "OT Rate", "OT Hour", "OT", "Allowance", "Salary Pay",
    #         "Advance", "TDS", "Lunch Cont.", "Total Deduct", "Net Pay", "Remarks"
    #     ]
    #
    #     # Create a cell format for center-aligning text.
    #     header_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_size': 8})
    #     center_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_size': 9})
    #     left_align_format = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'font_size': 9})
    #     right_align_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True, 'font_size': 9})
    #     report_title = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})
    #
    #     num_columns = len(headers)
    #
    #     # Write the headers to the Excel worksheet.
    #     for col, header in enumerate(headers):
    #         worksheet.write(4, col, header, header_format)
    #
    #     # Fetch the company data and build the company address.
    #     active_company = self.company
    #     company_name = active_company.name
    #     street = active_company.street or ""
    #     street2 = active_company.street2 or ""
    #     city = active_company.city or ""
    #     country = active_company.country_id.name if active_company.country_id else ""
    #     company_address = f"{street}, {street2}, {city}, {country}".strip(", ")
    #
    #     month, year = self.get_month_and_year(self.date_from)
    #
    #     # Merge the cells for the company name and address.
    #     worksheet.merge_range('A1:AB1', company_name, report_title)
    #     worksheet2.merge_range('A1:N1', company_name, report_title)
    #     worksheet.merge_range('A2:AB2', company_address, center_align_format)
    #     worksheet2.merge_range('A2:N2', company_address, center_align_format)
    #     worksheet2.merge_range('A3:N3', 'Salary Summary Sheet', center_align_format)
    #     worksheet.merge_range('A3:AB3', f'Salary for the month of: {month}-{year}', center_align_format)
    #     worksheet2.merge_range('A4:N4', f'Salary for the month of: {month}-{year}', center_align_format)
    #
    #     # Merge the cells for headers
    #     worksheet.merge_range('A4:A5', 'SL', center_align_format)
    #     worksheet.merge_range('B4:B5', 'ID', center_align_format)
    #     worksheet.merge_range('C4:C5', 'Name', center_align_format)
    #     worksheet.merge_range('D4:D5', 'Designation', center_align_format)
    #     worksheet.merge_range('E4:E5', 'Join Date', center_align_format)
    #     worksheet.merge_range('F4:F5', 'Payable days', center_align_format)
    #     worksheet.merge_range('G4:U4', 'Payable', center_align_format)
    #     worksheet.merge_range('V4:V5', 'Salary Pay', center_align_format)
    #     worksheet.merge_range('W4:Z4', 'Deduction', center_align_format)
    #     worksheet.merge_range('AA4:AA5', 'Net Pay', center_align_format)
    #     worksheet.merge_range('AB4:AB5', 'Remarks', center_align_format)
    #
    #     # Fetch active employees
    #     active_employee = self.env['hr.employee'].search([
    #         ('contract_ids.state', '=', 'open'),
    #         ('contract_ids.cost_center', '=', self.company.id)
    #     ])
    #
    #     # Group employees by department
    #     employees_data = {}
    #     for employee in active_employee:
    #         department = employee.department_id
    #         if not department:
    #             continue
    #         if department not in employees_data:
    #             employees_data[department] = []
    #         employees_data[department].append(employee)
    #
    #     sorted_departments = sorted(employees_data.keys(),
    #                                 key=lambda x: x.department_priority if hasattr(x, 'department_priority') else 0)
    #     row = 4
    #     total_days = self.calculate_total_days(self.date_from, self.date_to)
    #
    #     # Fetch attendance details
    #     attendance_details = self.env['attendance.details'].search([
    #         ('employee_id', 'in',
    #          [employee.employee_id_serial for employee in active_employee if employee.employee_id_serial]),
    #         ('date_from', '>=', self.date_from),
    #         ('date_to', '<=', self.date_to)
    #     ])
    #     attendance_details_dict = {record.employee_id: record for record in attendance_details}
    #
    #     # Grand totals
    #     grand_basic = grand_hrent = grand_medical = grand_transport = grand_food_allow = 0
    #     grand_gross = grand_attendance_bonus = grand_total_gross = grand_absent = 0
    #     grand_attendance_salary = grand_inc_arrear = grand_ot = grand_allowance = 0
    #     grand_salarypay = grand_advance = grand_tds = grand_lunch = grand_latededuct = 0
    #     grand_deduction = grand_consolidated_sum = 0
    #
    #     department_data_list = []
    #     emp_salary = []
    #
    #     for department in sorted_departments:
    #         department_employees = employees_data[department]
    #         department_name = department.name
    #
    #         # Department totals
    #         dept_totals = {
    #             'consolidated_sum': 0, 'basic': 0, 'hrent': 0, 'medical': 0,
    #             'transport': 0, 'food_allow': 0, 'gross': 0, 'attendance_bonus': 0,
    #             'total_gross': 0, 'absent': 0, 'attendance_salary': 0,
    #             'inc_arrear': 0, 'ot': 0, 'allowance': 0, 'salarypay': 0,
    #             'advance': 0, 'tds': 0, 'lunch': 0, 'latededuct': 0, 'deduction': 0
    #         }
    #
    #         row += 1
    #
    #         for employee in department_employees:
    #             # Calculate OT
    #             arrear_ot_hour = self.calculate_total_ot_hours(employee, self.date_from, self.date_to) if hasattr(self,
    #                                                                                                               'calculate_total_ot_hours') else 0
    #             arrear_ot = math.ceil(employee.ot_hour_rate * arrear_ot_hour) if arrear_ot_hour > 0 else 0
    #             ot_hour_rate = employee.ot_hour_rate
    #
    #             # Get attendance details - FIX: Handle None case
    #             attendance_detail = attendance_details_dict.get(employee.employee_id_serial)
    #             if attendance_detail:
    #                 payable_days = attendance_detail.payable_days or 0
    #                 absent_days = attendance_detail.absent_days or 0
    #                 total_leave_days = attendance_detail.total_leave_days or 0
    #                 total_late_days = attendance_detail.late_days or 0
    #             else:
    #                 # Set default values if attendance detail doesn't exist
    #                 payable_days = 0
    #                 absent_days = 0
    #                 total_leave_days = 0
    #                 total_late_days = 0
    #
    #             absent_late_days = total_days - payable_days
    #
    #             # Fetch employee related data
    #             payroll_component = self.get_payroll_components(employee) if hasattr(self,
    #                                                                                  'get_payroll_components') else {}
    #             employee_name = employee.name
    #             job_grade = employee.job_grade.id if employee.job_grade else False
    #             employee_id = employee.employee_id_serial or False
    #
    #             # Format join date
    #             join_date = employee.initial_employment_date
    #             if join_date:
    #                 join_date_formatted = join_date.strftime('%d-%m-%Y')
    #             else:
    #                 join_date_formatted = None
    #
    #             designation = employee.job_title or ""
    #
    #             # Get payroll components with defaults
    #             basic_salary = payroll_component.get('basic', 0)
    #             house_rent = payroll_component.get('house_rent', 0)
    #             medical = payroll_component.get('medical', 0)
    #             transport_allowance = payroll_component.get('transport_allowance', 0)
    #             food_allow = payroll_component.get('food_allowance', 0)
    #
    #             gross = employee.contract_id.wage if employee.contract_id else 0
    #
    #             # Attendance bonus logic
    #             if absent_days > 0 or total_leave_days > 3 or total_late_days > 2:
    #                 attendance_bonus = 0
    #             else:
    #                 attendance_bonus = 0
    #
    #             total_gross = gross + attendance_bonus
    #             daily_salary = gross / total_days if total_days > 0 else 0
    #
    #             # Calculate payable days
    #             total_public_holiday = attendance_detail.festival_days if attendance_detail else 0
    #             total_leave = self.total_leave(employee) if hasattr(self, 'total_leave') else 0
    #             weekend_days = attendance_detail.weekend if attendance_detail else 0
    #             total_present = attendance_detail.total_working_day if attendance_detail else 0
    #
    #             total_payable_days = total_present + total_public_holiday + total_leave + weekend_days
    #             total_payable_days = round(total_payable_days, 2)
    #
    #             if total_late_days > 3:
    #                 deduct_day = total_late_days // 3
    #                 total_payable_days = total_payable_days - deduct_day
    #
    #             if total_payable_days > total_days:
    #                 total_payable_days = total_days
    #
    #             attendance_salary = round(payable_days * daily_salary)
    #
    #             # Get contract values
    #             arrear = employee.contract_id.arrear if employee.contract_id else 0
    #             arrear_other = employee.contract_id.arrear_ot if employee.contract_id else 0
    #             total_allowances = employee.contract_id.allowance if employee.contract_id else 0
    #             allowance = round((total_allowances / total_days) * payable_days) if total_days > 0 else 0
    #
    #             advance_deduction = employee.contract_id.advance if employee.contract_id else 0
    #             late_deduction_salary = round(deduct_day * daily_salary) if total_late_days > 3 else 0
    #
    #             # Calculate absent deduction
    #             absent_deduction = 0
    #             if absent_late_days <= 5:
    #                 if join_date and join_date < self.date_from:
    #                     absent_deduction = round(
    #                         absent_late_days * (basic_salary / total_days)) if total_days > 0 else 0
    #                 else:
    #                     absent_deduction = round(absent_late_days * daily_salary)
    #             elif absent_late_days > 5:
    #                 absent_deduction = round(absent_late_days * daily_salary)
    #
    #             salary_pay = round(total_gross + arrear + arrear_ot + arrear_other + allowance - absent_deduction)
    #
    #             tds_deduction = employee.contract_id.tds_amount if employee.contract_id else 0
    #             other_deduction = 0
    #             lunch_deduction = self.get_employee_meal_cost(employee_id, self.date_from, self.date_to) if hasattr(
    #                 self, 'get_employee_meal_cost') else 0
    #
    #             total_deduction = lunch_deduction + tds_deduction + other_deduction + advance_deduction
    #             net_salary = round(max(salary_pay - total_deduction, 0))
    #
    #             # Write to worksheet
    #             worksheet.write(row, 0, row - 4, center_align_format)
    #             worksheet.write(row, 1, employee_id or "", center_align_format)
    #             worksheet.write(row, 2, employee_name, left_align_format)
    #             worksheet.write(row, 3, designation, left_align_format)
    #             worksheet.write(row, 4, join_date_formatted or "", center_align_format)
    #             worksheet.write(row, 5, "{:.2f}".format(payable_days), center_align_format)
    #             worksheet.write(row, 6, basic_salary, center_align_format)
    #             worksheet.write(row, 7, house_rent, center_align_format)
    #             worksheet.write(row, 8, medical, center_align_format)
    #             worksheet.write(row, 9, transport_allowance, center_align_format)
    #             worksheet.write(row, 10, food_allow, center_align_format)
    #             worksheet.write(row, 11, gross, center_align_format)
    #             worksheet.write(row, 12, attendance_bonus, center_align_format)
    #             worksheet.write(row, 13, total_gross, center_align_format)
    #             worksheet.write(row, 14, absent_deduction, center_align_format)
    #             worksheet.write(row, 15, attendance_salary, center_align_format)
    #             worksheet.write(row, 16, arrear, center_align_format)
    #             worksheet.write(row, 17, ot_hour_rate, center_align_format)
    #             worksheet.write(row, 18, arrear_ot_hour, center_align_format)
    #             worksheet.write(row, 19, arrear_ot + arrear_other, center_align_format)
    #             worksheet.write(row, 20, allowance, center_align_format)
    #             worksheet.write(row, 21, salary_pay, center_align_format)
    #             worksheet.write(row, 22, advance_deduction, center_align_format)
    #             worksheet.write(row, 23, tds_deduction, center_align_format)
    #             worksheet.write(row, 24, lunch_deduction, center_align_format)
    #             worksheet.write(row, 25, total_deduction, center_align_format)
    #             worksheet.write(row, 26, net_salary, center_align_format)
    #             worksheet.write(row, 27, "", center_align_format)
    #
    #             # Store employee data
    #             emp_data = {
    #                 "name": employee_name,
    #                 "designation": designation,
    #                 "job_grade": job_grade,
    #                 "join_date": join_date_formatted,
    #                 "payable_days": round(payable_days, 2),
    #                 "basic_salary": basic_salary,
    #                 "house_rent": house_rent,
    #                 "medical": medical,
    #                 "transport": transport_allowance,
    #                 "food_allow": food_allow,
    #                 "gross_salary": gross,
    #                 "attendance_bonus": attendance_bonus,
    #                 "total_gross": total_gross,
    #                 "absent_late_deduct": absent_deduction,
    #                 "attendance_salary": attendance_salary,
    #                 "increment_arrear": arrear,
    #                 "ot_hour_rate": ot_hour_rate,
    #                 "arrear_ot_hour": arrear_ot_hour,
    #                 "ot": arrear_ot + arrear_other,
    #                 "allowance": allowance,
    #                 "salary_pay": salary_pay,
    #                 "advance": advance_deduction,
    #                 "tds": tds_deduction,
    #                 "lunch_contribution": lunch_deduction,
    #                 "total_deduction": total_deduction,
    #                 "consolidated": net_salary,
    #                 "salary_month": self.date_from,
    #                 "company": self.company,
    #             }
    #             emp_salary.append(emp_data)
    #
    #             # Update department totals
    #             dept_totals['consolidated_sum'] += net_salary
    #             dept_totals['basic'] += basic_salary
    #             dept_totals['hrent'] += house_rent
    #             dept_totals['medical'] += medical
    #             dept_totals['transport'] += transport_allowance
    #             dept_totals['food_allow'] += food_allow
    #             dept_totals['gross'] += gross
    #             dept_totals['attendance_bonus'] += attendance_bonus
    #             dept_totals['total_gross'] += total_gross
    #             dept_totals['absent'] += absent_deduction
    #             dept_totals['attendance_salary'] += attendance_salary
    #             dept_totals['inc_arrear'] += arrear
    #             dept_totals['ot'] += arrear_ot + arrear_other
    #             dept_totals['allowance'] += allowance
    #             dept_totals['salarypay'] += salary_pay
    #             dept_totals['advance'] += advance_deduction
    #             dept_totals['tds'] += tds_deduction
    #             dept_totals['lunch'] += lunch_deduction
    #             dept_totals['latededuct'] += late_deduction_salary
    #             dept_totals['deduction'] += total_deduction
    #
    #             row += 1
    #
    #         # Write department subtotal
    #         sub_total_department = f"Sub-Total {department_name}"
    #         worksheet.write(row, 0, row - 4, center_align_format)
    #         worksheet.merge_range(row, 1, row, num_columns - 22, sub_total_department)
    #
    #         # Write department totals
    #         worksheet.write(row, num_columns - 22, dept_totals['basic'], right_align_format)
    #         worksheet.write(row, num_columns - 21, dept_totals['hrent'], right_align_format)
    #         worksheet.write(row, num_columns - 20, dept_totals['medical'], right_align_format)
    #         worksheet.write(row, num_columns - 19, dept_totals['transport'], right_align_format)
    #         worksheet.write(row, num_columns - 18, dept_totals['food_allow'], right_align_format)
    #         worksheet.write(row, num_columns - 17, dept_totals['gross'], right_align_format)
    #         worksheet.write(row, num_columns - 16, dept_totals['attendance_bonus'], right_align_format)
    #         worksheet.write(row, num_columns - 15, dept_totals['total_gross'], right_align_format)
    #         worksheet.write(row, num_columns - 14, dept_totals['absent'], right_align_format)
    #         worksheet.write(row, num_columns - 13, dept_totals['attendance_salary'], right_align_format)
    #         worksheet.write(row, num_columns - 12, dept_totals['inc_arrear'], right_align_format)
    #         worksheet.write(row, num_columns - 9, dept_totals['ot'], right_align_format)
    #         worksheet.write(row, num_columns - 8, dept_totals['allowance'], right_align_format)
    #         worksheet.write(row, num_columns - 7, dept_totals['salarypay'], right_align_format)
    #         worksheet.write(row, num_columns - 6, dept_totals['advance'], right_align_format)
    #         worksheet.write(row, num_columns - 5, dept_totals['tds'], right_align_format)
    #         worksheet.write(row, num_columns - 4, dept_totals['lunch'], right_align_format)
    #         worksheet.write(row, num_columns - 3, dept_totals['deduction'], right_align_format)
    #         worksheet.write(row, num_columns - 2, dept_totals['consolidated_sum'], right_align_format)
    #
    #         # Update grand totals
    #         grand_basic += dept_totals['basic']
    #         grand_hrent += dept_totals['hrent']
    #         grand_medical += dept_totals['medical']
    #         grand_transport += dept_totals['transport']
    #         grand_food_allow += dept_totals['food_allow']
    #         grand_gross += dept_totals['gross']
    #         grand_attendance_bonus += dept_totals['attendance_bonus']
    #         grand_total_gross += dept_totals['total_gross']
    #         grand_absent += dept_totals['absent']
    #         grand_attendance_salary += dept_totals['attendance_salary']
    #         grand_inc_arrear += dept_totals['inc_arrear']
    #         grand_ot += dept_totals['ot']
    #         grand_allowance += dept_totals['allowance']
    #         grand_salarypay += dept_totals['salarypay']
    #         grand_advance += dept_totals['advance']
    #         grand_tds += dept_totals['tds']
    #         grand_lunch += dept_totals['lunch']
    #         grand_latededuct += dept_totals['latededuct']
    #         grand_deduction += dept_totals['deduction']
    #         grand_consolidated_sum += dept_totals['consolidated_sum']
    #
    #         # Store department data for summary sheet
    #         department_data_list.append({
    #             'department_name': department_name,
    #             'total_gross': dept_totals['gross'],
    #             'total_absent': dept_totals['absent'],
    #             'total_attendance_salary': dept_totals['attendance_salary'],
    #             'total_inc_arrear': dept_totals['inc_arrear'],
    #             'total_ot': dept_totals['ot'],
    #             'total_allowance': dept_totals['allowance'],
    #             'total_salarypay': dept_totals['salarypay'],
    #             'total_advance': dept_totals['advance'],
    #             'total_tds': dept_totals['tds'],
    #             'total_lunch': dept_totals['lunch'],
    #             'department_consolidated_sum': dept_totals['consolidated_sum'],
    #         })
    #
    #         row += 1
    #
    #     # Add signature
    #     last_data_row = row
    #     signature_row = last_data_row + 1
    #     signature = "       Prepared By                      Checked By(F/A)                          AGM(F/T)                        ED                            Director/MD  "
    #     worksheet.merge_range(signature_row, 0, signature_row + 3, 22, signature)
    #
    #     # Add grand total
    #     grand_total = f"Grand-Total {company_name}"
    #     worksheet.merge_range(row, 0, row, num_columns - 20, grand_total)
    #     worksheet.write(row, num_columns - 20, grand_basic, right_align_format)
    #     worksheet.write(row, num_columns - 19, grand_hrent, right_align_format)
    #     worksheet.write(row, num_columns - 18, grand_medical, right_align_format)
    #     worksheet.write(row, num_columns - 17, grand_transport, right_align_format)
    #     worksheet.write(row, num_columns - 16, grand_food_allow, right_align_format)
    #     worksheet.write(row, num_columns - 15, grand_gross, right_align_format)
    #     worksheet.write(row, num_columns - 14, grand_attendance_bonus, right_align_format)
    #     worksheet.write(row, num_columns - 13, grand_total_gross, right_align_format)
    #     worksheet.write(row, num_columns - 12, grand_absent, right_align_format)
    #     worksheet.write(row, num_columns - 11, grand_attendance_salary, right_align_format)
    #     worksheet.write(row, num_columns - 10, grand_inc_arrear, right_align_format)
    #     worksheet.write(row, num_columns - 9, grand_ot, right_align_format)
    #     worksheet.write(row, num_columns - 8, grand_allowance, right_align_format)
    #     worksheet.write(row, num_columns - 7, grand_salarypay, right_align_format)
    #     worksheet.write(row, num_columns - 6, grand_advance, right_align_format)
    #     worksheet.write(row, num_columns - 5, grand_tds, right_align_format)
    #     worksheet.write(row, num_columns - 4, grand_lunch, right_align_format)
    #     worksheet.write(row, num_columns - 3, grand_deduction, right_align_format)
    #     worksheet.write(row, num_columns - 2, grand_consolidated_sum, right_align_format)
    #
    #     # Process summary sheet (worksheet2)
    #     grand_total_emp = 0
    #     grand_total_gross_sum = 0
    #     grand_total_absent = 0
    #     grand_total_attendance_salary = 0
    #     grand_total_inc_arrear = 0
    #     grand_total_arrear_salary = 0
    #     grand_total_other = 0
    #     grand_total_total_salary = 0
    #     grand_total_advance = 0
    #     grand_total_tds = 0
    #     grand_total_lunch = 0
    #     grand_total_net_pay = 0
    #
    #     for idx, data in enumerate(department_data_list, start=5):
    #         department_name = data['department_name']
    #         department_employees_count = self.env['hr.employee'].search_count([
    #             ('company_id', '=', self.company.id),
    #             ('department_id.name', '=', department_name),
    #             ('contract_ids.state', '=', 'open'),
    #             ('contract_ids.cost_center', '=', self.company.id)
    #         ])
    #
    #         sl_number = idx - 4  # Since idx starts at 5
    #         worksheet2.write(idx, 0, sl_number, center_align_format)
    #         worksheet2.write(idx, 1, data['department_name'], center_align_format)
    #         worksheet2.write(idx, 2, department_employees_count, center_align_format)
    #         worksheet2.write(idx, 3, data['total_gross'], center_align_format)
    #         worksheet2.write(idx, 4, data['total_absent'], center_align_format)
    #         worksheet2.write(idx, 5, data['total_attendance_salary'], center_align_format)
    #         worksheet2.write(idx, 6, data['total_inc_arrear'], center_align_format)
    #         worksheet2.write(idx, 7, data['total_ot'], center_align_format)
    #         worksheet2.write(idx, 8, data['total_allowance'], center_align_format)
    #         worksheet2.write(idx, 9, data['total_salarypay'], center_align_format)
    #         worksheet2.write(idx, 10, data['total_advance'], center_align_format)
    #         worksheet2.write(idx, 11, data['total_tds'], center_align_format)
    #         worksheet2.write(idx, 12, data['total_lunch'], center_align_format)
    #         worksheet2.write(idx, 13, data['department_consolidated_sum'], center_align_format)
    #
    #         # Update grand totals for summary sheet
    #         grand_total_emp += department_employees_count
    #         grand_total_gross_sum += data['total_gross']
    #         grand_total_absent += data['total_absent']
    #         grand_total_attendance_salary += data['total_attendance_salary']
    #         grand_total_inc_arrear += data['total_inc_arrear']
    #         grand_total_arrear_salary += data['total_ot']
    #         grand_total_other += data['total_allowance']
    #         grand_total_total_salary += data['total_salarypay']
    #         grand_total_advance += data['total_advance']
    #         grand_total_tds += data['total_tds']
    #         grand_total_lunch += data['total_lunch']
    #         grand_total_net_pay += data['department_consolidated_sum']
    #
    #     last_data_row = idx
    #     worksheet2.write(last_data_row + 1, 1, "Grand Total", center_align_format)
    #     worksheet2.write(last_data_row + 1, 2, grand_total_emp, center_align_format)
    #     worksheet2.write(last_data_row + 1, 3, grand_total_gross_sum, center_align_format)
    #     worksheet2.write(last_data_row + 1, 4, grand_total_absent, center_align_format)
    #     worksheet2.write(last_data_row + 1, 5, grand_total_attendance_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 6, grand_total_inc_arrear, center_align_format)
    #     worksheet2.write(last_data_row + 1, 7, grand_total_arrear_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 8, grand_total_other, center_align_format)
    #     worksheet2.write(last_data_row + 1, 9, grand_total_total_salary, center_align_format)
    #     worksheet2.write(last_data_row + 1, 10, grand_total_advance, center_align_format)
    #     worksheet2.write(last_data_row + 1, 11, grand_total_tds, center_align_format)
    #     worksheet2.write(last_data_row + 1, 12, grand_total_lunch, center_align_format)
    #     worksheet2.write(last_data_row + 1, 13, grand_total_net_pay, center_align_format)
    #
    #     signature_row = last_data_row + 2
    #     worksheet2.merge_range(signature_row, 0, signature_row + 3, 13, signature)
    #
    #     # Close the workbook
    #     workbook.close()
    #
    #     # Save the Excel workbook as a binary field
    #     report_data = output.getvalue()
    #     output.close()
    #     excel_file = base64.b64encode(report_data)
    #     self.excel_file = excel_file
    #     self.file_name = f"{self.company.name.replace(' ', '_')}_salary_sheet_report.xlsx"
    #
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'factory.salary.sheet.report.wizard',
    #         'target': 'new',
    #         'res_id': self.id,
    #     }

    def get_employee_meal_cost(self, employee_id_serial, date_from, date_to):
        meal = self.env['meal.meal'].search([
            ('employee_id', '=', employee_id_serial),
            ('meal_date_from', '>=', date_from),
            ('meal_date_to', '<=', date_to)
        ], limit=1)  # Limit to one record
        total_meal_cost = meal.emp_contribution if meal else 0.0
        return total_meal_cost

    def calculate_total_ot_hours(self, employee, date_from, date_to):
        """Calculate total OT hours for an eligible employee within the given date range."""
        if not employee.ot_eligible:
            return 0
        ot_records = self.env['employee.ot'].search([
            ('employee', '=', employee.id),
            ('ot_date', '>=', date_from),
            ('ot_date', '<=', date_to),
            ('state', '=', 'validated')
        ])
        return sum(ot_record.ot_hour for ot_record in ot_records)

    def total_leave(self, employee):
        leave_data = self.env['hr.leave'].search(
            [('employee_id', '=', employee.id),
             ('holiday_status_id', '!=', 'Leave Without Pay'),
             ('request_date_from', '>=', self.date_from),
             ('request_date_to', '<=', self.date_to)])
        approved_leave_hours = 0
        not_approved_leave_hours = 0
        day = 0
        for leave in leave_data:
            if leave.state == 'validate':
                if not leave.request_unit_hours and leave.number_of_days > 0:
                    day += leave.number_of_days
                    approved_leave_hours += day * 9
                approved_leave_hours += leave.leave_hours
                print(approved_leave_hours)
            else:
                not_approved_leave_hours += leave.leave_hours
        leave_days = approved_leave_hours / 9
        return leave_days

    def salary_generate_process(self):
        result = self.salary_sheet_report_generate()
        employees_salary = result['emp_salary']
        date_from = self.date_from
        date_to = self.date_to
        salary_obj = self.env['factory.salary.details']
        records_to_update = []
        records_to_create = []
        for employee_salary in employees_salary:
            employee = employee_salary.get('name').id
            company_id = employee_salary.get('company').id
            join_date_str = employee_salary.get('join_date')
            join_date = datetime.strptime(join_date_str, '%d-%m-%Y') if join_date_str else None
            existing_record = salary_obj.search([('employee', '=', employee), ('salary_month', '=', date_from)],
                                                limit=1)
            record_data = {
                'employee': employee,
                "designation": employee_salary.get('designation'),
                "employee_grade": employee_salary.get('job_grade'),
                'join_date': join_date,
                'payable_days': employee_salary.get('payable_days'),
                'basic_salary': employee_salary.get('basic_salary'),
                'house_rent': employee_salary.get('house_rent'),
                'medical': employee_salary.get('medical'),
                'transport': employee_salary.get('transport'),
                'food_allowance': employee_salary.get('food_allow'),
                'gross_salary': employee_salary.get('gross_salary'),
                'attendance_bonus': employee_salary.get('attendance_bonus'),
                'total_gross': employee_salary.get('total_gross'),
                'absent_late_deduct': employee_salary.get('absent_late_deduct'),
                'attendance_salary': employee_salary.get('attendance_salary'),
                'increment_arrear': employee_salary.get('increment_arrear'),
                'ot_rate': employee_salary.get('ot_hour_rate'),
                'ot_hour': employee_salary.get('arrear_ot_hour'),
                'ot': employee_salary.get('ot'),
                # 'allowance': employee_salary.get('allowance'),
                'salary_pay': employee_salary.get('salary_pay'),
                'advance': employee_salary.get('advance'),
                'tds': employee_salary.get('tds'),
                'lunch_contribution': employee_salary.get('lunch_contribution'),
                'total_deduction': employee_salary.get('total_deduction'),
                'consolidated': employee_salary.get('consolidated'),
                'salary_month': employee_salary.get('salary_month'),
                'company': company_id
            }
            if existing_record:
                records_to_update.append((existing_record, record_data))
            else:
                records_to_create.append(record_data)
        for existing_record, record_data in records_to_update:
            existing_record.write(record_data)
        salary_obj.create(records_to_create)

    def approved_salary_pdf_report(self):
        user_tz = self.env.user.tz or 'Asia/Dhaka'
        format_number = self.env['bank.forward']
        company = self.company
        salary_month = self.date_from
        salary_details = self.env['factory.salary.details'].search([
            ('company', '=', company.id),
            ('salary_month', '=', salary_month),
            # ('state', '=', 'm_approved')
        ])
        department_data = {}
        approval_dates = {}

        def get_local_time(utc_time, tz_str):
            if not utc_time:
                return None
            utc_time = pytz.utc.localize(utc_time)
            local_tz = timezone(tz_str)
            return utc_time.astimezone(local_tz).strftime('%d-%m-%Y %H:%M')

        for record in salary_details:
            department_name = record.department.name
            confirm_date = get_local_time(record.confirm_date, user_tz)
            hr_approved_date = get_local_time(record.hr_approved_date, user_tz)
            accounts_approved_date = get_local_time(record.accounts_approved_date, user_tz)
            finance_approved_date = get_local_time(record.finance_approved_date, user_tz)
            management_approved_date = get_local_time(record.management_approved_date, user_tz)
            approval_dates = {
                'confirm_date': confirm_date,
                'hr_approved_date': hr_approved_date,
                'accounts_approved_date': accounts_approved_date,
                'finance_approved_date': finance_approved_date,
                'management_approved_date': management_approved_date
            }
            if department_name not in department_data:
                department_data[department_name] = {
                    'records': [],
                    'subtotal': {
                        'department_name': department_name,
                        'total_gross': 0.0,
                        'gross_salary': 0.0,
                        'basic_salary': 0.0,
                        'house_rent': 0.0,
                        'medical': 0.0,
                        'transport': 0.0,
                        'food_allowance': 0.0,
                        'attendance_bonus': 0.0,
                        'absent_late_deduct': 0.0,
                        'attendance_salary': 0.0,
                        'increment_arrear': 0.0,
                        'ot_rate': 0.0,
                        'ot_hour': 0.0,
                        'ot': 0.0,
                        'salary_pay': 0.0,
                        'advance': 0.0,
                        'tds': 0.0,
                        'lunch_contribution': 0.0,
                        'total_deduction': 0.0,
                        'consolidated': 0.0,
                    }
                }
            department_data[department_name]['records'].append(record)
            department_data[department_name]['subtotal']['total_gross'] += record.total_gross
            department_data[department_name]['subtotal']['gross_salary'] += record.gross_salary
            department_data[department_name]['subtotal']['basic_salary'] += record.basic_salary
            department_data[department_name]['subtotal']['house_rent'] += record.house_rent
            department_data[department_name]['subtotal']['medical'] += record.medical
            department_data[department_name]['subtotal']['transport'] += record.transport
            department_data[department_name]['subtotal']['food_allowance'] += record.food_allowance
            department_data[department_name]['subtotal']['attendance_bonus'] += record.attendance_bonus
            department_data[department_name]['subtotal']['absent_late_deduct'] += record.absent_late_deduct
            department_data[department_name]['subtotal']['attendance_salary'] += record.attendance_salary
            department_data[department_name]['subtotal']['increment_arrear'] += record.increment_arrear
            department_data[department_name]['subtotal']['ot_rate'] += record.ot_rate
            department_data[department_name]['subtotal']['ot_hour'] += record.ot_hour
            department_data[department_name]['subtotal']['ot'] += record.ot
            department_data[department_name]['subtotal']['salary_pay'] += record.salary_pay
            department_data[department_name]['subtotal']['advance'] += record.advance
            department_data[department_name]['subtotal']['tds'] += record.tds
            department_data[department_name]['subtotal']['lunch_contribution'] += record.lunch_contribution
            department_data[department_name]['subtotal']['total_deduction'] += record.total_deduction
            department_data[department_name]['subtotal']['consolidated'] += record.consolidated
        report_data = []
        serial_number = 1
        for department, data in department_data.items():
            for record in data['records']:
                # Extract relevant fields from SalaryDetails record
                report_row = {
                    'SL': serial_number,
                    'employee': record.employee.name,
                    'designation': record.designation,
                    'job_grade': record.employee_grade.name,
                    'join_date': record.join_date,
                    'payable_days': record.payable_days,
                    'basic_salary': format_number.format_number_with_commas(record.basic_salary),
                    'house_rent': format_number.format_number_with_commas(record.house_rent),
                    'medical': format_number.format_number_with_commas(record.medical),
                    'transport': format_number.format_number_with_commas(record.transport),
                    'food_allowance': format_number.format_number_with_commas(record.food_allowance),
                    'gross_salary': format_number.format_number_with_commas(record.gross_salary),
                    'attendance_bonus': format_number.format_number_with_commas(record.attendance_bonus),
                    'total_gross': format_number.format_number_with_commas(record.total_gross),
                    'absent_late_deduct': format_number.format_number_with_commas(record.absent_late_deduct),
                    'attendance_salary': format_number.format_number_with_commas(record.attendance_salary),
                    'increment_arrear': format_number.format_number_with_commas(record.increment_arrear),
                    'ot_rate': format_number.format_number_with_commas(record.ot_rate),
                    'ot_hour': format_number.format_number_with_commas(record.ot_hour),
                    'ot': format_number.format_number_with_commas(record.ot),
                    'salary_pay': format_number.format_number_with_commas(record.salary_pay),
                    'advance': format_number.format_number_with_commas(record.advance),
                    'tds': format_number.format_number_with_commas(record.tds),
                    'lunch_contribution.': format_number.format_number_with_commas(record.lunch_contribution),
                    'total_deduction': format_number.format_number_with_commas(record.total_deduction),
                    'consolidated': format_number.format_number_with_commas(record.consolidated),
                    'remarks': record.remarks,
                    'state': record.state,
                }
                report_data.append(report_row)
                serial_number += 1
            # Add subtotal row for each department
            report_data.append({
                'SL': 'Sub-Total',
                'department': department,
                'basic_salary': format_number.format_number_with_commas(data['subtotal']['basic_salary']),
                'house_rent': format_number.format_number_with_commas(data['subtotal']['house_rent']),
                'medical': format_number.format_number_with_commas(data['subtotal']['medical']),
                'transport': format_number.format_number_with_commas(data['subtotal']['transport']),
                'food_allowance': format_number.format_number_with_commas(data['subtotal']['food_allowance']),
                'gross_salary': format_number.format_number_with_commas(data['subtotal']['gross_salary']),
                'attendance_bonus': format_number.format_number_with_commas(data['subtotal']['attendance_bonus']),
                'total_gross': format_number.format_number_with_commas(data['subtotal']['total_gross']),
                'absent_late_deduct': format_number.format_number_with_commas(data['subtotal']['absent_late_deduct']),
                'attendance_salary': format_number.format_number_with_commas(data['subtotal']['attendance_salary']),
                'increment_arrear': format_number.format_number_with_commas(data['subtotal']['increment_arrear']),
                'ot_rate': format_number.format_number_with_commas(data['subtotal']['ot_rate']),
                'ot_hour': format_number.format_number_with_commas(data['subtotal']['ot_hour']),
                'ot': format_number.format_number_with_commas(data['subtotal']['ot']),
                'salary_pay': format_number.format_number_with_commas(data['subtotal']['salary_pay']),
                'advance': format_number.format_number_with_commas(data['subtotal']['advance']),
                'tds': format_number.format_number_with_commas(data['subtotal']['tds']),
                'lunch_contribution': data['subtotal']['lunch_contribution'],
                'total_deduction': format_number.format_number_with_commas(data['subtotal']['total_deduction']),
                'consolidated': format_number.format_number_with_commas(data['subtotal']['consolidated']),
            })
        company_data = {
            'company_name': company.name,
            'company_street': company.street or '',
            'company_street2': company.street2 or '',
            'company_city': company.city or '',
            'company_country': company.country_id.name or '',
            'date_from': self.date_from.strftime('%B - %Y'),
            'date_to': self.date_to.strftime('%Y-%m-%d'),
            'signatory_designation': self.company.signatory_designation,
            'signatory': self.company.signatory.signature,
            'signatory_two': self.company.signatory_two.signature,
        }
        return self.env.ref('corporate_hr_reports.action_worker_salary_sheet_generate_report').report_action(self, data={
            'report_data': report_data, 'company_data': company_data, 'department_total': department_data,
            'approval_dates': approval_dates})


    def approved_salary_top_sheet_pdf_report(self):
        user_tz = self.env.user.tz or 'Asia/Dhaka'
        company = self.company
        salary_month = self.date_from
        salary_details = self.env['factory.salary.details'].search([
            ('company', '=', company.id),
            ('salary_month', '=', salary_month),
            # ('state', '=', 'm_approved')
        ])
        held_up_salaries, sum_held_up_salaries = self.calculate_held_up_salaries(company.id, salary_month)
        total_subtotal = {
            'total_gross': 0.0,
            'gross_salary': 0.0,
            'basic_salary': 0.0,
            'house_rent': 0.0,
            'medical': 0.0,
            'transport': 0.0,
            'food_allowance': 0.0,
            'attendance_bonus': 0.0,
            'absent_late_deduct': 0,
            'attendance_salary': 0,
            'increment_arrear': 0,
            'ot_rate': 0.0,
            'ot_hour': 0.0,
            'ot': 0.0,
            'salary_pay': 0.0,
            'advance': 0.0,
            'tds': 0.0,
            'lunch_contribution': 0.0,
            'total_deduction': 0.0,
            'consolidated': 0.0,
        }
        department_data = {}
        approval_dates = {}

        def get_local_time(utc_time, tz_str):
            if not utc_time:
                return None
            utc_time = pytz.utc.localize(utc_time)
            local_tz = timezone(tz_str)
            return utc_time.astimezone(local_tz).strftime('%d-%m-%Y %H:%M')

        for record in salary_details:
            department_name = record.department.name
            confirm_date = get_local_time(record.confirm_date, user_tz)
            hr_approved_date = get_local_time(record.hr_approved_date, user_tz)
            accounts_approved_date = get_local_time(record.accounts_approved_date, user_tz)
            finance_approved_date = get_local_time(record.finance_approved_date, user_tz)
            management_approved_date = get_local_time(record.management_approved_date, user_tz)
            approval_dates = {
                'confirm_date': confirm_date,
                'hr_approved_date': hr_approved_date,
                'accounts_approved_date': accounts_approved_date,
                'finance_approved_date': finance_approved_date,
                'management_approved_date': management_approved_date
            }
            if department_name not in department_data:
                department_data[department_name] = {
                    'records': [],
                    'subtotal': {
                        'department_name': department_name,
                        'total_gross': 0.0,
                        'gross_salary': 0.0,
                        'basic_salary': 0.0,
                        'house_rent': 0.0,
                        'medical': 0.0,
                        'transport': 0.0,
                        'food_allowance': 0.0,
                        'attendance_bonus': 0.0,
                        'absent_late_deduct': 0.0,
                        'attendance_salary': 0.0,
                        'increment_arrear': 0.0,
                        'ot_rate': 0.0,
                        'ot_hour': 0.0,
                        'ot': 0.0,
                        'salary_pay': 0.0,
                        'advance': 0.0,
                        'tds': 0.0,
                        'lunch_contribution': 0.0,
                        'total_deduction': 0.0,
                        'consolidated': 0.0,
                    }
                }
            department_data[department_name]['records'].append(record)
            department_data[department_name]['subtotal']['total_gross'] += record.total_gross
            department_data[department_name]['subtotal']['gross_salary'] += record.gross_salary
            department_data[department_name]['subtotal']['basic_salary'] += record.basic_salary
            department_data[department_name]['subtotal']['house_rent'] += record.house_rent
            department_data[department_name]['subtotal']['medical'] += record.medical
            department_data[department_name]['subtotal']['transport'] += record.transport
            department_data[department_name]['subtotal']['food_allowance'] += record.food_allowance
            department_data[department_name]['subtotal']['attendance_bonus'] += record.attendance_bonus
            department_data[department_name]['subtotal']['absent_late_deduct'] += record.absent_late_deduct
            department_data[department_name]['subtotal']['attendance_salary'] += record.attendance_salary
            department_data[department_name]['subtotal']['increment_arrear'] += record.increment_arrear
            department_data[department_name]['subtotal']['ot_rate'] += record.ot_rate
            department_data[department_name]['subtotal']['ot_hour'] += record.ot_hour
            department_data[department_name]['subtotal']['ot'] += record.ot
            department_data[department_name]['subtotal']['salary_pay'] += record.salary_pay
            department_data[department_name]['subtotal']['advance'] += record.advance
            department_data[department_name]['subtotal']['tds'] += record.tds
            department_data[department_name]['subtotal']['lunch_contribution'] += record.lunch_contribution
            department_data[department_name]['subtotal']['total_deduction'] += record.total_deduction
            department_data[department_name]['subtotal']['consolidated'] += record.consolidated
        report_data = []
        for department, data in department_data.items():
            subtotal = data['subtotal']
            for key, value in subtotal.items():
                if key != 'department_name':
                    total_subtotal[key] += value
            for record in data['records']:
                # Extract relevant fields from SalaryDetails record
                report_row = {
                    'SL': record.id,
                    'employee': record.employee.name,
                    'designation': record.designation,
                    'join_date': record.join_date,
                    'payable_days': record.payable_days,
                    'basic_salary': record.basic_salary,
                    'house_rent': record.house_rent,
                    'medical': record.medical,
                    'transport': record.transport,
                    'food_allowance': record.food_allowance,
                    'gross_salary': record.gross_salary,
                    'attendance_bonus': record.attendance_bonus,
                    'total_gross': record.total_gross,
                    'ot_rate': record.ot_rate,
                    'ot_hour': record.ot_hour,
                    'ot': record.ot,
                    'advance': record.advance,
                    'lunch_contribution.': record.lunch_contribution,
                    'total_deduction': record.total_deduction,
                    'consolidated': record.consolidated,
                    'remarks': record.remarks,
                    'state': record.state,
                }
                report_data.append(report_row)

            # Add subtotal row for each department
            report_data.append({
                'SL': 'Sub-Total',
                'department': department,
                'basic_salary': data['subtotal']['basic_salary'],
                'house_rent': data['subtotal']['house_rent'],
                'medical': data['subtotal']['medical'],
                'transport': data['subtotal']['transport'],
                'food_allowance': data['subtotal']['food_allowance'],
                'gross_salary': data['subtotal']['gross_salary'],
                'attendance_bonus': data['subtotal']['attendance_bonus'],
                'total_gross': data['subtotal']['total_gross'],
                'ot_rate': data['subtotal']['ot_rate'],
                'ot_hour': data['subtotal']['ot_hour'],
                'ot': data['subtotal']['ot'],
                'salary_pay': data['subtotal']['salary_pay'],
                'advance': data['subtotal']['advance'],
                'lunch_contribution': data['subtotal']['lunch_contribution'],
                'total_deduction': data['subtotal']['total_deduction'],
                'consolidated': data['subtotal']['consolidated'],
            })
        company_data = {
            'company_name': company.name,
            'company_street': company.street or '',
            'company_street2': company.street2 or '',
            'company_city': company.city or '',
            'company_country': company.country_id.name or '',
            'date_from': self.date_from.strftime('%B - %Y'),
            'date_to': self.date_to.strftime('%Y-%m-%d'),
            'signatory_designation': self.company.signatory_designation,
            'signatory': self.company.signatory.signature,
            'signatory_two': self.company.signatory_two.signature,
        }
        held_up_data = {
            'held_up_qty': len(held_up_salaries),
            'sum_held_up_salary': sum_held_up_salaries,
        }
        print('held_up_data', held_up_data)
        return self.env.ref('corporate_hr_reports.action_worker_salary_top_sheet_generate_report').report_action(self,
                                                                                                          data={
                                                                                                              'report_data': report_data,
                                                                                                              'company_data': company_data,
                                                                                                              'department_total': department_data,
                                                                                                              'total_subtotal': total_subtotal,
                                                                                                              'held_up_data': held_up_data,
                                                                                                              'approval_dates': approval_dates,
                                                                                                          })

    def calculate_held_up_salaries(self, company_id, salary_month):
        held_up_salaries = []
        sum_held_up_salaries = {
            'total_gross': 0.0,
            'gross_salary': 0.0,
            'attendance_bonus': 0.0,
            'ot_rate': 0.0,
            'ot_hour': 0.0,
            'ot': 0.0,
            'advance': 0.0,
            'tds': 0.0,
            'lunch_contribution': 0.0,
            'total_deduction': 0.0,
            'consolidated': 0.0,
        }
        held_up_salary_records = self.env['factory.salary.details'].search([
            ('company', '=', company_id),
            ('salary_month', '=', salary_month),
            ('salary_held_up', '=', 'held-up'),
        ])
        for salary in held_up_salary_records:
            held_up_salaries.append({
                'employee_name': salary.employee.name,
                'total_gross': salary.total_gross,
                'gross_salary': salary.gross_salary,
                'attendance_bonus': salary.attendance_bonus,
                'ot': salary.ot,
                'advance': salary.advance,
                'lunch_contribution': salary.lunch_contribution,
                'total_deduction': salary.total_deduction,
                'consolidated': salary.consolidated,
            })
        for salary in held_up_salaries:
            for key in sum_held_up_salaries:
                sum_held_up_salaries[key] += salary.get(key, 0.0)
        return held_up_salaries, sum_held_up_salaries