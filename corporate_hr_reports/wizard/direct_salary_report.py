from odoo import fields, models, api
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


class SalarySheetReports(models.TransientModel):
    _name = "direct.salary.sheet.report.wizard"
    _description = "direct Salary Sheet Reports Wizard"

    mode = fields.Boolean(default=False, string="Single Employee",
                          help="This is toggle button move and on this button for print single employee payslip")
    company = fields.Many2one('res.company', string="Company", required=True)
    employee_id = fields.Many2one('hr.employee', string="Employee")
    department = fields.Char(related='employee_id.department_id.name', string="Department")
    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('Excel File')
    month_selection = fields.Selection([(str(idx), month) for idx, month in enumerate(month_name) if month],
                                       string="Month", required=True)
    year = fields.Char(string="Year", required=True, default=lambda self: datetime.now().year)
    deduction_active = fields.Boolean(string="Deduction", default=False)
    deduction = fields.Integer(string="Deduction %")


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

    def basic_salary(self, employee):
        gross = employee.contract_id.wage or 0.0
        basic_salary = round(gross * 0.6)
        return basic_salary

    def house_rent(self, employee):
        gross = employee.contract_id.wage or 0.0
        basic_salary = round(gross * 0.6)
        house_rent = round(basic_salary * 0.5)
        return house_rent

    def medical(self, employee):
        gross = employee.contract_id.wage or 0.0
        basic_salary = round(gross * 0.6)
        medical = round(basic_salary * 0.1)
        return medical

    def transport_allowance(self, employee):
        gross = employee.contract_id.wage or 0.0
        basic_salary = round(gross * 0.6)
        house_rent = round(basic_salary * 0.5)
        medical = round(basic_salary * 0.1)
        transport = round(gross - basic_salary - house_rent - medical)
        return transport

    def public_holiday(self):
        public_holiday = self.env['resource.calendar.leaves'].search(
            [('date_from', '>=', self.date_from),
             ('date_to', '<=', self.date_to),
             ('resource_id', '=', False),
             ('company_id', '=', self.company.id)
             ])
        return len(public_holiday)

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
        print("day :", day)
        print("approved_leave_hours :", approved_leave_hours)
        leave_days = approved_leave_hours / 9
        return leave_days

    def total_present(self, employee):
        attendances = self.env['hr.attendance'].search(
            [('employee_id', '=', employee.id), ('emp_status', '!=', 'lieu'),
             ('check_in', '>=', self.date_from),
             ('check_in', '<=', self.date_to)])
        return len(attendances)

    def total_late(self, employee):
        late = self.env['hr.attendance'].search(
            [('employee_id', '=', employee.id), ('emp_status', '!=', 'lieu'),
             ('check_in', '>=', self.date_from),
             ('check_in', '<=', self.date_to),
             '|',
             ('late_approve', '=', False),
             ('late_adjusted', '=', False)
             ])
        return len(late)

    def get_employee_meal_cost(self, employee_id_serial, date_from, date_to):
        # Search for employee by their serial number (employee_id)
        employee = self.env['hr.employee'].search([
            ('employee_id_serial', '=', employee_id_serial)
        ], limit=1)
        if not employee:
            return 0.0
        # Get the employee's canteen from their contract
        meal_canteen_id = False
        if employee.contract_id and employee.contract_id.meal_canteen_id:
            meal_canteen_id = employee.contract_id.meal_canteen_id.id
        meals = self.env['meal.meal'].search([
            ('employee_id', '=', employee_id_serial),
            ('meal_date_from', '>=', date_from),
            ('meal_date_to', '<=', date_to)
        ])
        total_meal_cost = 0.0
        for meal in meals:
            meal_config = None
            meal_config = self.env['meal.config'].search([
                ('canteen', '=', meal_canteen_id),
                ('meal_month', '>=', meal.meal_date_from),
                ('meal_month', '<=', meal.meal_date_to)
            ], order='meal_month desc', limit=1)
            # 2. Same canteen, config month before meal end date
            if not meal_config:
                meal_config = self.env['meal.config'].search([
                    ('canteen', '=', meal_canteen_id),
                    ('meal_month', '<=', meal.meal_date_to)
                ], order='meal_month desc', limit=1)

            # 3. Same canteen, config month after meal start date
            if not meal_config:
                meal_config = self.env['meal.config'].search([
                    ('canteen', '=', meal_canteen_id),
                    ('meal_month', '>=', meal.meal_date_from)
                ], order='meal_month asc', limit=1)

            # 4. Any config with same canteen
            if not meal_config:
                meal_config = self.env['meal.config'].search([
                    ('canteen', '=', meal_canteen_id)
                ], order='meal_month desc', limit=1)

            # 5. Final fallback: any config
            if not meal_config:
                meal_config = self.env['meal.config'].search([], order='meal_month desc', limit=1)

            if meal_config:
                meal_cost = meal_config.employee_rate * meal.meal_qty
                total_meal_cost += meal_cost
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

    def get_employee_increment_amount(self, employee, date_from, date_to):
        """
        Returns the increment amount for the given employee if:
        - The increment is confirmed
        - The increment period overlaps with the salary period (date_from to date_to)
        Otherwise, returns 0.
        """
        increments = self.env['salary.increment'].search([
            ('state', '=', 'confirm'),
            ('effective_date', '<=', date_to),
            ('end_date', '>=', date_from),
        ])
        # Manually filter per employee
        employee_increments = increments.filtered(lambda inc: inc.employee_id.id == employee.id)
        if employee_increments:
            increment = employee_increments.sorted(lambda i: i.effective_date, reverse=True)[0]
            return increment.increment_amount
        return 0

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
            "SL", "Id", "Name", "Designation", "Join Date", "Payable days",
            "Basic", "H Rent", "Medical", "Transport", "Gross",
            "Absent/Late", "Attend salary", "Inc Arrear", "OT", "Allowance", "Salary Pay",
            "Advance", "TDS", "Lunch Cont.", "Total Deduct", "Net Pay", "Remarks"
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
        worksheet.merge_range('E4:E5', 'Join Date', center_align_format)
        worksheet.merge_range('F4:F5', 'Payable days', center_align_format)
        worksheet.merge_range('G4:P4', 'Payable', center_align_format)
        worksheet.merge_range('Q4:Q5', 'Salary Pay', center_align_format)
        worksheet.merge_range('R4:U4', 'Deduction', center_align_format)
        worksheet.merge_range('V4:V5', 'Net Pay', center_align_format)
        worksheet.merge_range('W4:W5', 'Remarks', center_align_format)
        # active_employee = self.env['hr.employee'].search([('contract_ids.state', '=', 'open'),
        #                                                   ('contract_ids.cost_center', '=', self.company.id)
        #                                                   ])
        active_employee = self.env['hr.employee'].search([
            ('contract_ids.state', '=', 'open'),
            '|',
            '&',
            ('contract_ids.salary_split', '=', True),  # Check salary split is enabled
            ('contract_ids.cost_center_split_ids.company', '=', self.company.id),
            # Match split cost center with the company
            '&',
            ('contract_ids.salary_split', '=', False),  # Check salary split is not enabled
            ('contract_ids.cost_center', '=', self.company.id)  # Match regular cost center with the company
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
        # ============= grand total for each item ======================
        emp_salary = []
        grand_consolidated_sum = 0
        grand_basic = 0
        grand_hrent = 0
        grand_medical = 0
        grand_transport = 0
        grand_others = 0
        grand_gross = 0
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
            total_others_of_department = 0
            total_gross_of_department = 0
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
                print("employee: ", employee.name)
                # increment_amount = self.get_employee_increment_amount(employee, self.date_from, self.date_to)
                # ===== Increment (Arrear) Logic =====
                salary_split = employee.contract_id.salary_split
                contract = employee.contract_id
                if salary_split:
                    cost_center_split = contract.cost_center_split_ids.filtered(
                        lambda split: split.company == self.company
                    )
                    if cost_center_split:
                        increment_amount = cost_center_split[0].increment_arrear
                    else:
                        # fallback to old logic if no split found
                        increment_amount = self.get_employee_increment_amount(employee, self.date_from, self.date_to)
                else:
                    increment_amount = self.get_employee_increment_amount(employee, self.date_from, self.date_to)

                # payable_days = self.monthly_all_employee_attendance_generate(employee)
                # print("payable_days ", payable_days)
                arrear_ot = 0
                arrear_ot_hour = self.calculate_total_ot_hours(employee, self.date_from, self.date_to)
                if arrear_ot_hour > 0:
                    ot_hour_rate_rounded = round(employee.ot_hour_rate, 2)
                    arrear_ot = round(ot_hour_rate_rounded * arrear_ot_hour)
                attendance_detail = attendance_details_dict.get(employee.employee_id_serial)
                if attendance_detail:
                    payable_days = attendance_detail.payable_days
                else:
                    payable_days = 0
                absent_late_days = total_days - payable_days
                # ---------------------------------------------------
                # Fetch employee related data.
                employee = employee
                employee_name = employee.name
                employee_id = employee.employee_id_serial or False
                if employee.initial_employment_date:
                    join_date = employee.initial_employment_date
                    join_date_formatted = join_date.strftime('%d-%m-%Y')
                else:
                    join_date_formatted = None
                designation = employee.job_title
                total_late_days = self.total_late(employee)
                salary_split = employee.contract_id.salary_split
                contract = employee.contract_id
                gross = 0
                if contract.salary_split:
                    # Fetch the cost center-specific gross salary
                    cost_center_split = contract.cost_center_split_ids.filtered(
                        lambda split: split.company == self.company
                    )
                    if cost_center_split:
                        gross = cost_center_split[0].salary
                else:
                    gross = contract.wage
                deduction_day = total_late_days // 3
                if salary_split:
                    basic_salary = self.basic_salary(employee)
                    basic_salary = int(basic_salary / 2)
                else:
                    basic_salary = self.basic_salary(employee)
                if salary_split:
                    house_rent = self.house_rent(employee)
                    house_rent = int(house_rent / 2)
                else:
                    house_rent = self.house_rent(employee)
                if salary_split:
                    medical = self.medical(employee)
                    medical = int(medical / 2)
                else:
                    medical = self.medical(employee)
                if salary_split:
                    transport_allowance = self.transport_allowance(employee)
                    transport_allowance = int(transport_allowance / 2)
                else:
                    transport_allowance = self.transport_allowance(employee)
                # gross = employee.contract_id.wage,
                daily_salary = gross / total_days
                daily_salary_basic = basic_salary / total_days
                # ---------------------------------------------------
                total_public_holiday = self.public_holiday()
                total_leave = self.total_leave(employee)
                weekend_days = self.calculate_weekend_days(employee, self.date_from, self.date_to)
                total_present = self.total_present(employee)
                total_payable_days = total_present + total_public_holiday + total_leave + weekend_days
                total_payable_days = round(total_payable_days, 2)
                if total_late_days > 3:
                    deduct_day = total_late_days // 3
                    total_payable_days = total_payable_days - deduct_day
                if total_payable_days > total_days:
                    total_payable_days = total_days
                # main code
                # attendance_salary = round(payable_days * daily_salary)
                # arrear = employee.contract_id.arrear
                arrear = increment_amount
                arrear_other = employee.contract_id.arrear_ot
                arrear_ot_others = arrear_ot + arrear_other
                # total_allowances = employee.contract_id.allowance
                if salary_split:
                    cost_center_split = contract.cost_center_split_ids.filtered(
                        lambda split: split.company == self.company
                    )
                    if cost_center_split:
                        total_allowances = cost_center_split[0].allowance
                    else:
                        total_allowances = employee.contract_id.allowance
                else:
                    total_allowances = employee.contract_id.allowance

                allowance = round((total_allowances / total_days) * payable_days)

                # 25% deduct from gross===============================================
                # cutoff_date = datetime.strptime('01-03-2025', '%d-%m-%Y').date()
                # if employee.initial_employment_date and employee.initial_employment_date < cutoff_date:
                #     percent_deduct = contract.wage * 0.25
                # else:
                #     percent_deduct = 0
                gross_deduction = 0
                if self.deduction_active and self.deduction > 0:
                    gross_deduction = gross * (self.deduction / 100)
                advance_deduction = employee.contract_id.advance + gross_deduction
                # late_deduction_salary = round(deduction_day * daily_salary)
                late_deduction_salary = round(deduction_day * daily_salary_basic)
                absent_days = max(0, total_days - total_present - total_leave - weekend_days - total_public_holiday)
                # absent_deduction = round(absent_late_days * daily_salary)
                join_date = employee.initial_employment_date
                resign_date = employee.end_date_of_contract
                current_month_start = self.date_from
                if join_date and (join_date >= current_month_start):
                    absent_deduction = round(absent_late_days * daily_salary)
                elif resign_date and (resign_date >= current_month_start):
                    # Employee resigned in current month
                    # We also need to check resign date is within the month range
                    if resign_date <= self.date_to:
                        # Employee resigned within current month period
                        absent_deduction = round(absent_late_days * daily_salary)
                    else:
                        # Resign date is after this month, use basic deduction
                        absent_deduction = round(absent_late_days * daily_salary_basic)
                else:
                    absent_deduction = round(absent_late_days * daily_salary_basic)
                # attendance_salary = round(payable_days * daily_salary)
                attendance_salary = gross - absent_deduction
                salary_pay = round(attendance_salary + arrear + arrear_ot + arrear_other + allowance)
                if salary_split:
                    # tds_deduction = employee.contract_id.tds_amount
                    # tds_deduction = int(tds_deduction / 2)
                    # Get the TDS amount from the cost center split for the current company
                    cost_center_split = contract.cost_center_split_ids.filtered(
                        lambda split: split.company == self.company
                    )
                    if cost_center_split:
                        tds_deduction = cost_center_split[0].tds_amount
                    else:
                        # Fallback to contract TDS amount if no cost center split found
                        tds_deduction = employee.contract_id.tds_amount
                else:
                    tds_deduction = employee.contract_id.tds_amount
                other_deduction = 0
                if salary_split:
                    lunch_deduction = self.get_employee_meal_cost(employee_id, self.date_from, self.date_to)
                    lunch_deduction = int(lunch_deduction / 2)
                else:
                    lunch_deduction = self.get_employee_meal_cost(employee_id, self.date_from, self.date_to)
                # lunch_deduction = employee.contract_id.meal_amount,
                # main code total_deduction
                # total_deduction = lunch_deduction + tds_deduction + other_deduction + advance_deduction
                total_deduction = lunch_deduction + tds_deduction + other_deduction + advance_deduction + absent_deduction
                if payable_days == 0:
                    total_deduction = 0
                # main code net_salary
                # net_salary = round(max(salary_pay - total_deduction, 0))
                if payable_days == 0:
                    net_salary = 0
                else:
                    net_salary = round(max(gross + arrear + arrear_ot + arrear_other + allowance - total_deduction, 0))
                # Populate data in the worksheet row for the current employee.
                worksheet.write(row, 0, row - 4, center_align_format)  # Serial Number
                worksheet.write(row, 1, employee_id, center_align_format)  # Employee Id
                worksheet.write(row, 2, employee_name, left_align_format)  # Employee Name
                worksheet.write(row, 3, designation, left_align_format)  # Designation
                worksheet.write(row, 4, join_date_formatted, center_align_format)  # Join Date
                # worksheet.write(row, 5, total_payable_days, center_align_format)  # earned_day
                worksheet.write(row, 5, "{:.2f}".format(payable_days), center_align_format)  # earned_day
                worksheet.write(row, 6, basic_salary, center_align_format)  # basic_salary
                worksheet.write(row, 7, house_rent, center_align_format)  # house rent
                worksheet.write(row, 8, medical, center_align_format)  # medical
                worksheet.write(row, 9, transport_allowance, center_align_format)  # conveyance
                # worksheet.write(row, 10, '', center_align_format)  # conveyance
                worksheet.write(row, 10, gross, center_align_format)  # GROSS
                worksheet.write(row, 11, absent_deduction, center_align_format)  # total_absent
                worksheet.write(row, 12, attendance_salary, center_align_format)  # total_income
                worksheet.write(row, 13, arrear, center_align_format)  # increment arrear
                worksheet.write(row, 14, arrear_ot_others, center_align_format)  # increment arrear
                worksheet.write(row, 15, allowance, center_align_format)  # increment arrear
                worksheet.write(row, 16, salary_pay, center_align_format)  # increment arrear
                worksheet.write(row, 17, advance_deduction, center_align_format)  # advance_deduction
                worksheet.write(row, 18, tds_deduction, center_align_format)  # stamp_deduction
                worksheet.write(row, 19, lunch_deduction, center_align_format)  # other_deduction
                # worksheet.write(row, 20, late_deduction_salary, center_align_format)  # other_deduction
                worksheet.write(row, 20, total_deduction, center_align_format)  # total_deduction
                worksheet.write(row, 21, net_salary, center_align_format)  # actual_earn_balance
                worksheet.write(row, 22, "          ", center_align_format)  # Signature
                # Populate other data for this employee, such as income details.
                emp_data = {
                    "name": employee,
                    "designation": designation,
                    "join_date": join_date_formatted,
                    "payable_days": round(payable_days, 2),
                    "basic_salary": basic_salary,
                    "house_rent": house_rent,
                    "medical": medical,
                    "transport": transport_allowance,
                    "gross_salary": gross,
                    "absent_late_deduct": absent_deduction,
                    "attendance_salary": attendance_salary,
                    "increment_arrear": arrear,
                    "ot": arrear_ot_others,
                    "allowance": allowance,
                    "salary_pay": salary_pay,
                    "advance": advance_deduction,
                    "tds": tds_deduction,
                    "lunch_contribution": lunch_deduction,
                    "total_deduction": total_deduction,
                    "consolidated": net_salary,
                    "salary_month": self.date_from,
                    "company": self.company,
                    "salary_split": salary_split if salary_split is not None else False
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
                total_gross_of_department += gross
                total_absent_of_department += absent_deduction
                total_attendance_salary_of_department += attendance_salary
                total_inc_arrear_of_department += arrear
                total_ot_of_department += arrear_ot_others
                total_allowance_of_department += allowance
                total_salarypay_of_department += salary_pay
                total_advance_of_department += advance_deduction
                total_tds_of_department += tds_deduction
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
                'total_gross': total_gross_of_department,
                'total_absent': absent_deduction,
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
            worksheet.merge_range(row, 1, row, num_columns - 20, sub_total_department)
            # ============ Write the department wise sum for each item =========================
            worksheet.write(row, num_columns - 17, total_basic_of_department, right_align_format)
            grand_basic += total_basic_of_department
            worksheet.write(row, num_columns - 16, total_hrent_of_department, right_align_format)
            grand_hrent += total_hrent_of_department
            worksheet.write(row, num_columns - 15, total_medical_of_department, right_align_format)
            grand_medical += total_medical_of_department
            worksheet.write(row, num_columns - 14, total_transport_of_department, right_align_format)
            grand_transport += total_transport_of_department
            worksheet.write(row, num_columns - 13, total_gross_of_department, right_align_format)
            grand_gross += total_gross_of_department
            worksheet.write(row, num_columns - 12, absent_deduction, right_align_format)
            grand_absent += absent_deduction
            worksheet.write(row, num_columns - 11, total_attendance_salary_of_department, right_align_format)
            grand_attendance_salary += total_attendance_salary_of_department
            worksheet.write(row, num_columns - 10, total_inc_arrear_of_department, right_align_format)
            grand_inc_arrear += total_inc_arrear_of_department
            worksheet.write(row, num_columns - 9, total_ot_of_department, right_align_format)
            grand_ot += total_ot_of_department
            worksheet.write(row, num_columns - 8, total_allowance_of_department, right_align_format)
            grand_allowance += total_allowance_of_department
            worksheet.write(row, num_columns - 7, total_salarypay_of_department, right_align_format)
            grand_salarypay += total_salarypay_of_department
            worksheet.write(row, num_columns - 6, total_advance_of_department, right_align_format)
            grand_advance += total_advance_of_department
            worksheet.write(row, num_columns - 5, total_tds_of_department, right_align_format)
            grand_tds += total_tds_of_department
            worksheet.write(row, num_columns - 4, total_lunch_of_department, right_align_format)
            grand_lunch += total_lunch_of_department
            # worksheet.write(row, num_columns - 4, total_latededuct_of_department, right_align_format)
            # grand_latededuct += total_latededuct_of_department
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
        worksheet.write(row, num_columns - 17, grand_basic, right_align_format)
        worksheet.write(row, num_columns - 16, grand_hrent, right_align_format)
        worksheet.write(row, num_columns - 15, grand_medical, right_align_format)
        worksheet.write(row, num_columns - 14, grand_transport, right_align_format)
        worksheet.write(row, num_columns - 13, grand_gross, right_align_format)
        worksheet.write(row, num_columns - 12, grand_absent, right_align_format)
        worksheet.write(row, num_columns - 11, grand_attendance_salary, right_align_format)
        worksheet.write(row, num_columns - 10, grand_inc_arrear, right_align_format)
        worksheet.write(row, num_columns - 9, grand_ot, right_align_format)
        worksheet.write(row, num_columns - 8, grand_allowance, right_align_format)
        worksheet.write(row, num_columns - 7, grand_salarypay, right_align_format)
        worksheet.write(row, num_columns - 6, grand_advance, right_align_format)
        worksheet.write(row, num_columns - 5, grand_tds, right_align_format)
        worksheet.write(row, num_columns - 4, grand_lunch, right_align_format)
        # worksheet.write(row, num_columns - 4, grand_latededuct, right_align_format)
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
            'res_model': 'direct.salary.sheet.report.wizard',
            'target': 'new',
            'res_id': self.id,
            'emp_salary': emp_salary
        }

    def monthly_all_employee_attendance_generate(self, employee):
        # Get all employee data from hr.employee model
        total_days = self.calculate_total_days(self.date_from, self.date_to)
        employee_domain = [
            ('contract_ids.state', '=', 'open'),
            ('id', '=', employee.id)
        ]
        if self.department:
            employee_domain.append(('department_id', '=', self.department.id))
        employees = self.env['hr.employee'].search(employee_domain)
        # Create a dictionary to store attendance status for all employees
        employees_attendance = {}
        for employee in employees:
            employee_id = employee.employee_id_serial
            name = employee.name
            designation = employee.job_title
            department = employee.department_id.name
            join_date = employee.initial_employment_date
            employees_attendance[employee_id] = {
                'employeeId': employee_id,
                'name': name,
                'designation': designation,
                'department': department,
                'join_date': join_date,
                'check_in': {},
                'late': 0,
            }

        domain = [
            ('check_in', '>=', self.date_from),
            ('check_in', '<=', self.date_to),
            # ('employee_id.company_id', '=', self.company.id),
            ('employee_id', '=', employee.id),
        ]
        if self.department:
            domain.append(('employee_id.department_id', '=', self.department.id))
        atten = self.env['hr.attendance'].search(domain)
        # Only consider departments that belong to the selected company
        department_domain = [('company_id', '=', self.company.id)]
        departments = self.env['hr.department'].search(department_domain)
        # employees_attendance = {}
        leave_domain = [
            ('date_from', '>=', self.date_from),
            ('date_to', '<=', self.date_to),
            ('employee_id', '=', employee.id)
        ]
        if self.department:
            leave_domain.append(('employee_id.department_id', '=', self.department.id))
        leave_records = self.env['hr.leave'].search(leave_domain)
        print("leave_records", leave_records)
        # local_tz = pytz.timezone('Asia/Dhaka')
        for rec in atten:
            employee_id = rec.employee_id.employee_id_serial
            join_date = rec.employee_id.initial_employment_date
            name = rec.employee_id.name
            designation = rec.employee_id.job_title
            department = rec.employee_id.department_id.name
            # check_in_localized = rec.check_in.replace(tzinfo=timezone.utc).astimezone(local_tz)
            check_in_localized = rec.check_in
            check_in_datetime = check_in_localized.strftime('%H:%M:%S')
            check_in_date = check_in_localized.strftime('%d-%m-%y')
            late = rec.late_check_in
            late_approved = rec.late_approve
            late_adjusted = rec.late_adjusted
            status = rec.emp_status
            if employee_id in employees_attendance:
                if check_in_date not in employees_attendance[employee_id]['check_in']:
                    employees_attendance[employee_id]['check_in'][check_in_date] = {
                        'check_in_datetime': [check_in_datetime], 'status': status}
                else:
                    employees_attendance[employee_id]['check_in'][check_in_date]['check_in_datetime'].append(
                        check_in_datetime)
                if not (late_approved or late_adjusted):
                    employees_attendance[employee_id]['late'] += 1 if late else 0
        ########
        for leave in leave_records:
            if leave.state == 'validate':
                employee_id = leave.employee_id.employee_id_serial
                # employeeid = leave.employee_id.id
                leave_type = leave.holiday_status_id.name
                # leave_quantity = leave.number_of_days
                leave_quantity = leave.leave_hours
                print("leave_quantity", leave_quantity)
                if employee_id in employees_attendance:
                    if 'leaves' not in employees_attendance[employee_id]:
                        employees_attendance[employee_id]['leaves'] = {
                            'casual_leave': 0,
                            'sick_leave': 0,
                            'lwp': 0,
                            'lieu_leave': 0,
                            'special_leave': 0,
                            'short_leave': 0,
                            'total_leave': 0,
                        }
                    if leave_type == 'Casual Leave':
                        employees_attendance[employee_id]['leaves']['casual_leave'] += leave_quantity
                    elif leave_type == 'Sick Leave':
                        employees_attendance[employee_id]['leaves']['sick_leave'] += leave_quantity
                    elif leave_type == 'Leave Without Pay':
                        employees_attendance[employee_id]['leaves']['lwp'] += leave_quantity
                    elif leave_type == 'Lieu Leave':
                        employees_attendance[employee_id]['leaves']['lieu_leave'] += leave_quantity
                    elif leave_type == 'Special Leave':
                        employees_attendance[employee_id]['leaves']['special_leave'] += leave_quantity
                    elif leave_type == 'Short Leave':
                        employees_attendance[employee_id]['leaves']['short_leave'] += leave_quantity
                    employees_attendance[employee_id]['leaves']['total_leave'] += leave_quantity
                else:
                    print(f"Employee {employee_id} not found in attendance data.")
        #######
        # ---------- department and designation priority sorting -------------------
        result = sorted(list(employees_attendance.values()), key=lambda x: (
            self.get_department_priority(x['department'], departments),
            self.get_job_designation_priority(x['designation'], x['department'])
        ))

        print(employees_attendance)
        workbook = xlwt.Workbook(encoding='utf-8')
        worksheet = workbook.add_sheet('Monthly All Employee Attendance Report')
        # attendance_dates = sorted(set([att_date for emp_att in result for att_date in emp_att['check_in']]))
        date_range_list = [self.date_from + timedelta(days=i) for i in range((self.date_to - self.date_from).days + 1)]
        attendance_dates = [date.strftime('%d-%m-%y') for date in date_range_list]
        attendance_day = [date.strftime('%d') for date in date_range_list]
        print("attendance dates: -------------", attendance_day)
        # Add report title, address and date range
        title_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center')
        department_style = xlwt.easyxf('font: bold on; align: vert center, horiz left')
        num_columns = 5 + len(attendance_dates) + 9 - 1
        # Add company name and address
        active_company = self.company
        company_name = active_company.name
        street = active_company.street
        street2 = active_company.street2
        city = active_company.city
        # state = active_company.state_id.name
        country = active_company.country_id.name
        # Build the company address
        company_address = f"{street}, {street2}, {city}, {country}"
        worksheet.write_merge(0, 0, 0, num_columns, company_name, title_style)
        worksheet.write_merge(1, 1, 0, num_columns, company_address, title_style)
        month_name = self.date_from.strftime('%B %Y')
        date_range = f"{self.date_from.strftime('%d-%m-%Y')} to {self.date_to.strftime('%d-%m-%Y')} \t ({month_name}) \n Monthly Attendance Report "
        worksheet.write_merge(2, 2, 0, num_columns, date_range, title_style)
        date_range_row_height = 600
        worksheet.row(2).height_mismatch = True
        worksheet.row(2).height = date_range_row_height
        header_style = xlwt.easyxf('font: bold on; align: wrap on, vert center, horiz center;')
        header_style.font.height = 0x090
        centered_style = xlwt.easyxf('align:vertical center, horizontal center;')
        worksheet.col(2).width = 5000
        designation_style = xlwt.easyxf('align:vertical center, horizontal center;')
        designation_style.alignment.wrap = 1
        worksheet.col(1).width = 5000
        name_style = xlwt.easyxf('align:vertical center, horizontal center;')
        name_style.alignment.wrap = 1
        new_column_index = 3 + len(attendance_dates)  # column for late days
        worksheet.col(new_column_index).width = 800  # column for late days
        late_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on; ')
        late_format.font.height = 0x090
        new_column_index = 4 + len(attendance_dates)  # column for WH
        worksheet.col(new_column_index).width = 950  # column for WH
        new_column_index = 5 + len(attendance_dates)  # column for FH
        worksheet.col(new_column_index).width = 900  # column for FH
        new_column_index = 6 + len(attendance_dates)  # column for CL
        worksheet.col(new_column_index).width = 900  # column for CL
        new_column_index = 7 + len(attendance_dates)  # column for SL
        worksheet.col(new_column_index).width = 900  # column for SL
        new_column_index = 8 + len(attendance_dates)  # column for LWP
        worksheet.col(new_column_index).width = 900  # column for LWP
        new_column_index = 9 + len(attendance_dates)  # column for lieu
        worksheet.col(new_column_index).width = 900  # column for lieu
        new_column_index = 10 + len(attendance_dates)  # column for total leave
        worksheet.col(new_column_index).width = 900  # column for total leave
        new_column_index = 11 + len(attendance_dates)  # column for absent
        worksheet.col(new_column_index).width = 900  # column for absent
        new_column_index = 12 + len(attendance_dates)  # column for twd
        worksheet.col(new_column_index).width = 900  # column for twd
        new_column_index = 13 + len(attendance_dates)  # column for payable days
        worksheet.col(new_column_index).width = 900  # column for payable days
        leave_format = xlwt.easyxf('align:rotation 90, vertical center, horizontal center; font: bold on;')
        leave_format.font.height = 0x090
        date_style = xlwt.easyxf(num_format_str='dd-mm-yyyy')
        # Adjust row numbers for headers and data
        header_row = 3
        data_start_row = 4
        worksheet.write(header_row, 0, 'ID', header_style)
        worksheet.write(header_row, 1, 'Name', header_style)
        worksheet.write(header_row, 2, 'Designation', header_style)
        # worksheet.write(header_row, 3, 'Department', header_style)
        # worksheet.write(header_row, 4, 'Join Date', header_style)
        ##########
        num_leave_columns = 3
        num_columns += num_leave_columns
        worksheet.write(header_row, 3 + len(attendance_dates), 'Late Days', late_format)  # New column
        # as per text length row height will be increase
        row_height = 1100
        worksheet.row(header_row).height_mismatch = True
        worksheet.row(header_row).height = row_height
        worksheet.write(header_row, 4 + len(attendance_dates), 'WH', header_style)  # New column
        worksheet.write(header_row, 5 + len(attendance_dates), 'FH', header_style)  # New column
        worksheet.write(header_row, 6 + len(attendance_dates), 'CL(Hour)', leave_format)
        worksheet.write(header_row, 7 + len(attendance_dates), 'ML(Hour)', leave_format)
        worksheet.write(header_row, 8 + len(attendance_dates), 'LWP(Hour)', leave_format)
        worksheet.write(header_row, 9 + len(attendance_dates), 'Lieu', leave_format)
        worksheet.write(header_row, 10 + len(attendance_dates), 'SPL', leave_format)
        worksheet.write(header_row, 11 + len(attendance_dates), 'Total Leave(D)', leave_format)
        worksheet.write(header_row, 12 + len(attendance_dates), 'Absent', leave_format)
        worksheet.write(header_row, 13 + len(attendance_dates), 'TWD', leave_format)
        worksheet.write(header_row, 14 + len(attendance_dates), 'Payable Days', leave_format)
        #################
        # Set a fixed width for the columns starting from column index 3 (adjust as needed).
        fixed_column_width = 1000  # Adjust the width as needed.
        for i in range(3, 3 + len(attendance_dates)):
            worksheet.col(i).width = fixed_column_width
        for i, attendance_date in enumerate(attendance_dates):
            # day_of_month = datetime.strptime(attendance_date, '%d-%m-%y').strftime('%d')
            day_of_month = date_range_list[i].day
            worksheet.write(header_row, i + 3, day_of_month, header_style)
        row = data_start_row
        # ----
        payable_days = 0
        # departments mapping if multi-company activated it will use selected company
        department_mapping = {}
        for department in departments:
            department_mapping[department.name] = department

        department_groups = {}
        for employee_attendance in result:
            department = employee_attendance['department']
            if department not in department_groups:
                department_groups[department] = []
            department_groups[department].append(employee_attendance)

        for department, employees in department_groups.items():
            department_record = department_mapping.get(department)
            if department_record:
                department_priority = department_record.department_priority
            else:
                department_priority = float('inf')
            worksheet.write_merge(row, row, 0, num_columns - 1, department, department_style)
            row += 1
            # ----------designation priority sorting -------------------
            employees = sorted(employees, key=lambda x: (
                department_priority if department_priority != float('inf') else x['department'],
                self.get_job_designation_priority(x['designation'], x['department'])
            ))
            for employee_attendance in employees:
                print(" employee_attendance  ;", employee_attendance)
                total_absent = 0
                total_working_day = 0
                total_lieu = 0
                total_cl = 0
                total_sl = 0
                total_lwp = 0
                total_short_leave = 0
                total_spl_leave = 0
                total_public_holiday = 0
                employee_id = employee_attendance['employeeId']
                employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
                if employee:
                    contract = employee.contract_id
                    if contract:
                        resource_calendar = contract.resource_calendar_id
                        if resource_calendar:
                            hours_per_day = resource_calendar.hours_per_day
                            print("Hours per day:+++++++++++++++++++++++++++++++++++++++++++++++++++++++",
                                  hours_per_day)
                            # Now you can use 'hours_per_day' as needed in your calculations.
                        else:
                            print("Employee has no associated resource calendar.")
                    else:
                        print("Employee has no associated contract.")
                else:
                    print("Employee not found.")
                name = employee_attendance['name']
                print("emp name :", name)
                designation = employee_attendance['designation']
                department = employee_attendance['department']
                department_record = department_mapping.get(department)
                if department_record:
                    department_priority = department_record.department_priority
                else:
                    department_priority = float('inf')
                join_date = employee_attendance['join_date']
                attendance_records = employee_attendance['check_in']
                ###########
                late_days = employee_attendance.get('late', 0)  # Get the total late days count
                deduct_weekend = self.count_deductible_weekends(employee_id, self.date_from, self.date_to)
                print("deduct_weekend+++++++++++++++++++++++++ ", deduct_weekend)
                weekend = self.count_weekends(employee_id, self.date_from, self.date_to)
                weekend_total = weekend - deduct_weekend
                public_holiday = self.get_global_leave_count(self.date_from, self.date_to)
                print("public_holiday", public_holiday)
                casual_leave = employee_attendance.get('leaves', {}).get('casual_leave', 0)
                print("casual_leave", casual_leave)
                sick_leave = employee_attendance.get('leaves', {}).get('sick_leave', 0)
                ###########
                worksheet.write(row, 0, employee_id, centered_style)
                worksheet.write(row, 1, name, name_style)
                # as per text length row height will be increase
                text_length = len(name)
                row_height = 300 * (text_length // 30)
                worksheet.row(row).height_mismatch = True
                worksheet.row(row).height = row_height
                worksheet.write(row, 2, designation, designation_style)
                # as per text length row height will be increase
                if not designation:
                    text_length = 6
                else:
                    # Calculate the length when 'designation' is True
                    text_length = len(designation)
                # text_length = len(designation)
                row_height = 300 * (text_length // 30)
                worksheet.row(row).height_mismatch = True
                worksheet.row(row).height = row_height
                # worksheet.write(row, 3, department, centered_style)
                # worksheet.write(row, 4, join_date.strftime('%d-%m-%Y') if join_date else None, date_style)
                ##########
                for i, report_attendance_date in enumerate(attendance_dates):
                    col = i + 3
                    if self.is_global_leave(report_attendance_date, employee_id):  # Check for global leave
                        worksheet.write(row, col, 'FH', centered_style)
                        total_public_holiday += 1
                        print("test", report_attendance_date)
                    elif self.is_casual_leave(report_attendance_date, employee_id):  # Provide the employee_id
                        worksheet.write(row, col, 'CL', centered_style)
                        cl_leave = self.casual_leave_count(employee_id)
                        total_cl = cl_leave
                        cl_hour = self.is_casual_leave(report_attendance_date, employee_id)
                        if cl_hour < 9:
                            total_working_day += 1
                    elif self.is_lieu_leave(report_attendance_date, employee_id):  # Provide the employee_id
                        # worksheet.write(row, col, 'LL', centered_style)
                        # total_lieu += 1
                        lieu_leave_type = self.is_lieu_leave(report_attendance_date, employee_id)
                        print("lieu_leave_type", lieu_leave_type)
                        if lieu_leave_type == 'half':
                            worksheet.write(row, col, 'LL(H)', centered_style)
                            # total_lieu += 0.5
                            total_working_day += 1
                        elif lieu_leave_type == 'full':
                            worksheet.write(row, col, 'LL', centered_style)
                            total_lieu += 1
                    elif self.is_sick_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'ML', centered_style)
                        sl_leave = self.sick_leave_count(employee_id)
                        sl_hour = self.is_sick_leave(report_attendance_date, employee_id)
                        total_sl = sl_leave
                        if sl_hour < 9:
                            total_working_day += 1
                    elif self.is_lwp_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'LWP', centered_style)
                        lwp_leave_count = self.lwp_leave_count(employee_id)
                        lwp_leave = self.is_lwp_leave(report_attendance_date, employee_id)
                        total_lwp = lwp_leave_count
                        if lwp_leave < 9:
                            total_working_day += 1
                    elif self.is_short_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'SL', centered_style)
                        short_leave = self.is_short_leave(report_attendance_date, employee_id)
                        total_short_leave += short_leave
                        if short_leave < 9:
                            total_working_day += 1
                    elif self.is_special_leave(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'SPL', centered_style)
                        spl_leave = self.special_leave_count(employee_id)
                        total_spl_leave = spl_leave
                        spl_hour = self.is_special_leave(report_attendance_date, employee_id)
                        if spl_hour < 9:
                            total_working_day += 1
                    elif self.is_weekend(report_attendance_date, employee_id):
                        worksheet.write(row, col, 'WH', centered_style)
                    elif report_attendance_date in attendance_records:
                        status = employee_attendance['check_in'].get(report_attendance_date, {}).get('status', False)
                        if status == 'travel':
                            worksheet.write(row, col, 'T', centered_style)
                        else:
                            worksheet.write(row, col, 'P', centered_style)
                        total_working_day += 1
                    else:
                        worksheet.write(row, col, "A", centered_style)
                        total_absent += 1
                worksheet.write(row, 3 + len(attendance_dates), late_days, centered_style)
                worksheet.write(row, 4 + len(attendance_dates), weekend_total, centered_style)
                worksheet.write(row, 5 + len(attendance_dates), total_public_holiday, centered_style)
                worksheet.write(row, 6 + len(attendance_dates), total_cl, centered_style)
                worksheet.write(row, 7 + len(attendance_dates), total_sl, centered_style)
                worksheet.write(row, 8 + len(attendance_dates), total_lwp, centered_style)
                worksheet.write(row, 9 + len(attendance_dates), total_lieu, centered_style)
                worksheet.write(row, 10 + len(attendance_dates), total_spl_leave, centered_style)
                total_cl_days = total_cl / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_lwp_days = total_lwp / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_sl_days = total_sl / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_lieu_days = total_lieu  # here hours_per_day is this employee Working Schedule hours
                print("lieu days", total_lieu_days)
                total_spl_leave_days = total_spl_leave / hours_per_day  # here hours_per_day is this employee Working Schedule hours
                total_short_leave_days = total_short_leave / hours_per_day
                total_leave = total_cl_days + total_sl_days + total_lieu_days + total_spl_leave_days
                total_leave = "{:.2f}".format(total_leave)
                # a = self.is_leave_total(employee_id)
                worksheet.write(row, 11 + len(attendance_dates), total_leave, centered_style)
                worksheet.write(row, 12 + len(attendance_dates), total_absent, centered_style)
                worksheet.write(row, 13 + len(attendance_dates), total_working_day, centered_style)
                payable_days = total_working_day + weekend_total + total_public_holiday + total_cl_days + int(
                    total_sl_days) + total_lieu_days + total_spl_leave_days
                initial_payable = total_days - total_absent - total_lwp_days
                if payable_days > total_days:
                    payable_days = total_days
                if initial_payable < payable_days:
                    payable_days = initial_payable
                if late_days >= 3:
                    deduct = late_days // 3
                    payable_days = payable_days - deduct
                worksheet.write(row, 14 + len(attendance_dates), int(payable_days), centered_style)
                row += 1
                print("tata %s, %s, %s, %s, %s, %s, %s", name, weekend_total, total_public_holiday, total_cl,
                      total_lieu, total_leave, total_working_day, payable_days, deduct_weekend)
        return payable_days

    def find_weekend_dates(self, employee_id, date_from, date_to):
        current_date = date_from
        weekend_dates = []
        while current_date <= date_to:
            contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
            if contract:
                if contract.friday and current_date.weekday() == 4:  # 4 represents Friday
                    weekend_dates.append(current_date.strftime('%Y-%m-%d'))
                elif contract.saturday and current_date.weekday() == 5:  # 5 represents Saturday
                    weekend_dates.append(current_date.strftime('%Y-%m-%d'))
            current_date += timedelta(days=1)
        return weekend_dates

    def count_deductible_weekends(self, employee_id, date_from, date_to):
        weekend_dates = self.find_weekend_dates(employee_id, date_from, date_to)
        print("weekend_dates :", weekend_dates)
        deduct_weekend = 0
        employee_contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
        # Check if the employee's contract has both friday and saturday set to True
        if employee_contract and employee_contract.friday and employee_contract.saturday:
            # print("Skipping logic for employee with contract on both Friday and Saturday")
            # return 0  # No deductions for employees with contracts on both Friday and Saturday
            for weekend_date in weekend_dates:
                previous_day = (date.fromisoformat(weekend_date) - timedelta(days=1)).strftime('%Y-%m-%d')
                day_before_previous = (date.fromisoformat(weekend_date) - timedelta(days=2)).strftime('%Y-%m-%d')
                next_day = (date.fromisoformat(weekend_date) + timedelta(days=1)).strftime('%Y-%m-%d')
                next_day_after = (date.fromisoformat(weekend_date) + timedelta(days=2)).strftime('%Y-%m-%d')
                absent_previous_day = self.is_absent_previous(employee_id, day_before_previous)
                absent_next_day = self.is_absent_next(employee_id, next_day)
                absent_next_day_after = self.is_absent_next(employee_id, next_day_after)
                print("absent_next_day:", absent_next_day)
                print("absent_next_day_after:", absent_next_day_after)
                # Check if both next days are absent, then deduct 1
                if absent_previous_day and absent_next_day_after:
                    deduct_weekend += 1
            print("deduct_weekend  :", deduct_weekend)
            return deduct_weekend
        else:
            for weekend_date in weekend_dates:
                previous_day = (date.fromisoformat(weekend_date) - timedelta(days=1)).strftime('%Y-%m-%d')
                print("previous_day :**************************", previous_day)
                next_day = (date.fromisoformat(weekend_date) + timedelta(days=1)).strftime('%Y-%m-%d')
                print("next_day :", next_day)
                absent_previous = self.is_absent_previous(employee_id, previous_day)
                absent_next = self.is_absent_next(employee_id, next_day)
                print("absent_previous  :", absent_previous)
                print("absent_next  :", absent_next)
                # Check if absent_previous returns absent or leave, and absent_next returns absent or leave
                if (absent_previous == 0 or absent_previous == 1) and (absent_next == 0 or absent_next == 1):
                    deduct_weekend += 1
            print("deduct_weekend  :", deduct_weekend)
            return deduct_weekend

    def is_absent_previous(self, employee_id, attendance_date):
        absent = 0
        leave = 1
        # if employee join date is > attendance date then don't count deduct weekend
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        attendance_date_obj = date.fromisoformat(attendance_date)
        if not employee or (
                employee.initial_employment_date and attendance_date_obj < employee.initial_employment_date):
            return None
        # ----------------------
        attendance_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('check_in', '>=', attendance_date + ' 00:00:00'),
            ('check_in', '<=', attendance_date + ' 23:59:59'),
        ]
        attendance_record = self.env['hr.attendance'].search(attendance_domain)
        leave_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('request_date_from', '=', attendance_date),
            ('request_date_to', '=', attendance_date),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '!=', 'Lieu Leave'),
            ('number_of_hours_display', '>', 8)
        ]
        leave_records = self.env['hr.leave'].search(leave_domain)
        domain = [
            ('date_from', '<=', attendance_date),
            ('date_to', '>=', attendance_date),
            ('resource_id', '=', False)
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        if not attendance_record and not leave_records and not global_leave:
            return absent
        if not attendance_record and leave_records:
            return leave

    def is_absent_next(self, employee_id, attendance_date):
        absent = 0
        leave = 1
        # if employee join date is > attendance date then don't count deduct weekend
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        attendance_date_obj = date.fromisoformat(attendance_date)
        if not employee or (
                employee.initial_employment_date and attendance_date_obj < employee.initial_employment_date):
            return None
        # ------------------------
        attendance_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('check_in', '>=', attendance_date + ' 00:00:00'),
            ('check_in', '<=', attendance_date + ' 23:59:59'),
        ]
        attendance_record = self.env['hr.attendance'].search(attendance_domain)
        leave_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('request_date_from', '=', attendance_date),
            ('request_date_to', '=', attendance_date),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '!=', 'Lieu Leave'),
            ('number_of_hours_display', '>', 8)
        ]
        leave_records = self.env['hr.leave'].search(leave_domain)
        domain = [
            ('date_from', '<=', attendance_date),
            ('date_to', '>=', attendance_date),
            ('resource_id', '=', False)
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        print("global_leave ", global_leave)
        if not attendance_record and not leave_records and not global_leave:
            return absent
        if not attendance_record and leave_records:
            return leave

    def count_weekends(self, employee_id, date_from, date_to):
        count = 0
        current_date = date_from
        contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)])
        while current_date <= date_to:
            # contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)])
            initial_employment_date = contract.initial_employment_date
            end_date_of_contract = contract.end_date_of_contract
            if (initial_employment_date and initial_employment_date > current_date) or \
                    (end_date_of_contract and end_date_of_contract < current_date):
                # If the current date is outside the contract period, skip counting weekends
                current_date += timedelta(days=1)
                continue
            if contract and contract.contract_id.friday and current_date.weekday() == 4:
                count += 1  # Count Friday as a weekend day
            elif contract and contract.contract_id.saturday and current_date.weekday() == 5:
                count += 1  # Count Saturday as a weekend day
            current_date += timedelta(days=1)
        return count

    def get_global_leave_count(self, date_from, date_to):
        date_from_datetime = datetime.combine(date_from, datetime.min.time())
        date_to_datetime = datetime.combine(date_to, datetime.max.time())

        domain = [
            ('date_from', '<=', date_to_datetime),
            ('date_to', '>=', date_from_datetime),
            ('resource_id', '=', False),
            ('company_id', '=', self.company.id)
        ]
        global_leave_count = self.env['resource.calendar.leaves'].search_count(domain)
        return global_leave_count

    def is_weekend(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date = datetime.strptime(date_string, '%d-%m-%y').date()
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        initial_employment_date = employee.initial_employment_date
        end_date_of_contract = employee.end_date_of_contract
        if initial_employment_date and initial_employment_date > date:
            return False
        if end_date_of_contract and end_date_of_contract < date:
            return False
        if self.is_global_leave(date_string, employee_id):
            return False
        # Fetch contract details for the employee
        contract = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)]).contract_id
        # Check if the current date is a weekend based on the employee's contract
        if contract and contract.friday and date_obj.weekday() == 4:  # 4 represents Friday
            return True
        elif contract and contract.saturday and date_obj.weekday() == 5:  # 5 represents Saturday
            return True
        return False

    def is_global_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        date = datetime.strptime(date_string, '%d-%m-%y').date()
        previous_date = date - timedelta(days=1)
        next_date = date + timedelta(days=1)
        initial_employment_date = None
        employee = self.env['hr.employee'].search([('employee_id_serial', '=', employee_id)], limit=1)
        end_date_of_contract = employee.end_date_of_contract
        if employee:
            initial_employment_date = employee.initial_employment_date
        if initial_employment_date and initial_employment_date > date:
            return False
        if end_date_of_contract and end_date_of_contract < date:
            return False
        # Check absences for previous and next days
        if self.is_absence(previous_date, employee_id) and self.is_absence(next_date, employee_id):
            return False
        date_from_datetime = datetime.combine(date_obj, datetime.min.time())
        date_to_datetime = datetime.combine(date_obj, datetime.max.time())
        print("date_to_datetime", date_to_datetime)
        domain = [
            ('date_from', '<=', date_to_datetime),
            ('date_to', '>=', date_from_datetime),
            ('resource_id', '=', False),
            # ('company_id', '=', self.company.id),
            ('company_id', '=', employee.company_id.id)
        ]
        global_leave = self.env['resource.calendar.leaves'].search(domain)
        return bool(global_leave)

    def is_absence(self, date, employee_id):
        date_from_datetime = datetime.combine(date, datetime.min.time())
        date_to_datetime = datetime.combine(date, datetime.max.time())
        attendance_domain = [
            ('employee_id.employee_id_serial', '=', employee_id),
            ('check_in', '>=', date_from_datetime),
            ('check_in', '<=', date_to_datetime),
        ]
        attendance_record = self.env['hr.attendance'].search(attendance_domain)
        return not bool(attendance_record)

    def is_casual_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Casual Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def casual_leave_count(self, employee_id):  # Add employee_id as an argument
        # date_obj = datetime.strptime(date_string, '%d-%m-%y').date()
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Casual Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_lieu_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Lieu Leave')
        ])
        if leave_records:
            return 'half' if leave_records.request_unit_half else 'full'
        else:
            return None  # Or any other default value if no records are found

    def is_sick_leave(self, date_string, employee_id):  # Add employee_id as an argument
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Sick Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def sick_leave_count(self, employee_id):  # Add employee_id as an argument
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Sick Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def lwp_leave_count(self, employee_id):
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Leave Without Pay')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def is_lwp_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Leave Without Pay')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def is_short_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Short Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def is_special_leave(self, date_string, employee_id):
        date_obj = datetime.strptime(date_string, '%d-%m-%y')
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '<=', date_obj),
            ('request_date_to', '>=', date_obj),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Special Leave')
        ])
        total_leave_hours = sum(
            leave_record.leave_hours if leave_record.request_unit_hours else leave_record.number_of_hours_display
            for leave_record in leave_records
        )
        return total_leave_hours

    def special_leave_count(self, employee_id):
        leave_records = self.env['hr.leave'].search([
            ('employee_id.employee_id_serial', '=', employee_id),  # Use the provided employee_id argument
            ('request_date_from', '>=', self.date_from),
            ('request_date_to', '<=', self.date_to),
            ('state', '=', 'validate'),
            ('holiday_status_id.name', '=', 'Special Leave')
        ])
        total_leave_hours = 0
        for leave_record in leave_records:
            if leave_record.request_unit_hours:
                total_leave_hours += leave_record.leave_hours
            else:
                total_leave_hours += leave_record.number_of_hours_display
        return total_leave_hours

    def get_department_priority(self, department_name, departments):
        matching_departments = departments.filtered(lambda dep: dep.name == department_name)
        if matching_departments:
            # Sort the matching departments based on department_priority
            sorted_departments = sorted(matching_departments, key=lambda dep: dep.department_priority, reverse=True)
            return sorted_departments[0].department_priority
        return float('inf')

    def get_job_designation_priority(self, designation, department_id):
        employee = self.env['hr.employee'].search([
            ('job_id.name', '=', designation),
            ('department_id', '=', department_id),
        ], limit=1)
        if employee:
            job = employee.job_id
            if job:
                return job.designation_priority
        return float('inf')

    def salary_generate_process(self):
        result = self.salary_sheet_report_generate()
        employees_salary = result['emp_salary']
        date_from = self.date_from
        date_to = self.date_to
        salary_obj = self.env['salary.details']
        records_to_update = []
        records_to_create = []
        for employee_salary in employees_salary:
            employee = employee_salary.get('name').id
            company_id = employee_salary.get('company').id
            join_date_str = employee_salary.get('join_date')
            join_date = datetime.strptime(join_date_str, '%d-%m-%Y') if join_date_str else None
            salary_split = employee_salary.get('salary_split', True)
            existing_record = salary_obj.search([('employee', '=', employee), ('salary_month', '=', date_from)],
                                                limit=1)
            record_data = {
                'employee': employee,
                "designation": employee_salary.get('designation'),
                'join_date': join_date,
                'payable_days': employee_salary.get('payable_days'),
                'basic_salary': employee_salary.get('basic_salary'),
                'house_rent': employee_salary.get('house_rent'),
                'medical': employee_salary.get('medical'),
                'transport': employee_salary.get('transport'),
                'gross_salary': employee_salary.get('gross_salary'),
                'absent_late_deduct': employee_salary.get('absent_late_deduct'),
                'attendance_salary': employee_salary.get('attendance_salary'),
                'increment_arrear': employee_salary.get('increment_arrear'),
                'ot': employee_salary.get('ot'),
                'allowance': employee_salary.get('allowance'),
                'salary_pay': employee_salary.get('salary_pay'),
                'advance': employee_salary.get('advance'),
                'tds': employee_salary.get('tds'),
                'lunch_contribution': employee_salary.get('lunch_contribution'),
                'total_deduction': employee_salary.get('total_deduction'),
                'consolidated': employee_salary.get('consolidated'),
                'salary_month': employee_salary.get('salary_month'),
                'company': company_id
            }
            if existing_record and not salary_split:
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
        salary_details = self.env['salary.details'].search([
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
                        'gross_salary': 0.0,
                        'basic_salary': 0.0,
                        'house_rent': 0.0,
                        'medical': 0.0,
                        'transport': 0.0,
                        'absent_late_deduct': 0.0,
                        'attendance_salary': 0.0,
                        'increment_arrear': 0.0,
                        'ot': 0.0,
                        'allowance': 0.0,
                        'salary_pay': 0.0,
                        'advance': 0.0,
                        'tds': 0.0,
                        'lunch_contribution': 0.0,
                        'total_deduction': 0.0,
                        'consolidated': 0.0,
                    }
                }
            department_data[department_name]['records'].append(record)
            department_data[department_name]['subtotal']['gross_salary'] += record.gross_salary
            department_data[department_name]['subtotal']['basic_salary'] += record.basic_salary
            department_data[department_name]['subtotal']['house_rent'] += record.house_rent
            department_data[department_name]['subtotal']['medical'] += record.medical
            department_data[department_name]['subtotal']['transport'] += record.transport
            department_data[department_name]['subtotal']['absent_late_deduct'] += record.absent_late_deduct
            department_data[department_name]['subtotal']['attendance_salary'] += record.attendance_salary
            department_data[department_name]['subtotal']['increment_arrear'] += record.increment_arrear
            department_data[department_name]['subtotal']['ot'] += record.ot
            department_data[department_name]['subtotal']['allowance'] += record.allowance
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
                    'join_date': record.join_date,
                    'payable_days': record.payable_days,
                    'basic_salary': format_number.format_number_with_commas(record.basic_salary),
                    'house_rent': format_number.format_number_with_commas(record.house_rent),
                    'medical': format_number.format_number_with_commas(record.medical),
                    'transport': format_number.format_number_with_commas(record.transport),
                    'gross_salary': format_number.format_number_with_commas(record.gross_salary),
                    'absent_late_deduct': format_number.format_number_with_commas(record.absent_late_deduct),
                    'attendance_salary': format_number.format_number_with_commas(record.attendance_salary),
                    'increment_arrear': format_number.format_number_with_commas(record.increment_arrear),
                    'ot': format_number.format_number_with_commas(record.ot),
                    'allowance': format_number.format_number_with_commas(record.allowance),
                    'salary_pay': format_number.format_number_with_commas(record.salary_pay),
                    'advance': format_number.format_number_with_commas(record.advance),
                    'tds': format_number.format_number_with_commas(record.tds),
                    'lunch_contribution': format_number.format_number_with_commas(record.lunch_contribution),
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
                'gross_salary': format_number.format_number_with_commas(data['subtotal']['gross_salary']),
                'absent_late_deduct': format_number.format_number_with_commas(data['subtotal']['absent_late_deduct']),
                'attendance_salary': format_number.format_number_with_commas(data['subtotal']['attendance_salary']),
                'increment_arrear': format_number.format_number_with_commas(data['subtotal']['increment_arrear']),
                'ot': format_number.format_number_with_commas(data['subtotal']['ot']),
                'allowance': format_number.format_number_with_commas(data['subtotal']['allowance']),
                'salary_pay': format_number.format_number_with_commas(data['subtotal']['salary_pay']),
                'advance': format_number.format_number_with_commas(data['subtotal']['advance']),
                'tds': format_number.format_number_with_commas(data['subtotal']['tds']),
                'lunch_contribution': format_number.format_number_with_commas(int(data['subtotal']['lunch_contribution'])),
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
        print("department Data", department_data)
        print("approval_dates :", approval_dates)
        return self.env.ref('corporate_hr_reports.action_salary_sheet_generate_report').report_action(self, data={
            'report_data': report_data, 'company_data': company_data, 'department_total': department_data,
            'approval_dates': approval_dates})

    def approved_salary_top_sheet_pdf_report(self):
        user_tz = self.env.user.tz or 'Asia/Dhaka'
        company = self.company
        salary_month = self.date_from
        salary_details = self.env['salary.details'].search([
            ('company', '=', company.id),
            ('salary_month', '=', salary_month),
            # ('state', '=', 'm_approved')
        ])
        held_up_salaries, sum_held_up_salaries = self.calculate_held_up_salaries(company.id, salary_month)
        total_subtotal = {
            'gross_salary': 0.0,
            'basic_salary': 0.0,
            'house_rent': 0.0,
            'medical': 0.0,
            'transport': 0.0,
            'absent_late_deduct': 0.0,
            'attendance_salary': 0.0,
            'increment_arrear': 0.0,
            'ot': 0.0,
            'allowance': 0.0,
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
                        'gross_salary': 0.0,
                        'basic_salary': 0.0,
                        'house_rent': 0.0,
                        'medical': 0.0,
                        'transport': 0.0,
                        'absent_late_deduct': 0.0,
                        'attendance_salary': 0.0,
                        'increment_arrear': 0.0,
                        'ot': 0.0,
                        'allowance': 0.0,
                        'salary_pay': 0.0,
                        'advance': 0.0,
                        'tds': 0.0,
                        'lunch_contribution': 0.0,
                        'total_deduction': 0.0,
                        'consolidated': 0.0,
                    }
                }
            department_data[department_name]['records'].append(record)
            department_data[department_name]['subtotal']['gross_salary'] += record.gross_salary
            department_data[department_name]['subtotal']['basic_salary'] += record.basic_salary
            department_data[department_name]['subtotal']['house_rent'] += record.house_rent
            department_data[department_name]['subtotal']['medical'] += record.medical
            department_data[department_name]['subtotal']['transport'] += record.transport
            department_data[department_name]['subtotal']['absent_late_deduct'] += record.absent_late_deduct
            department_data[department_name]['subtotal']['attendance_salary'] += record.attendance_salary
            department_data[department_name]['subtotal']['increment_arrear'] += record.increment_arrear
            department_data[department_name]['subtotal']['ot'] += record.ot
            department_data[department_name]['subtotal']['allowance'] += record.allowance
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
                    'gross_salary': record.gross_salary,
                    'absent_late_deduct': record.absent_late_deduct,
                    'attendance_salary': record.attendance_salary,
                    'increment_arrear': record.increment_arrear,
                    'ot': record.ot,
                    'allowance': record.allowance,
                    'salary_pay': record.salary_pay,
                    'advance': record.advance,
                    'tds': record.tds,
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
                'gross_salary': data['subtotal']['gross_salary'],
                'absent_late_deduct': data['subtotal']['absent_late_deduct'],
                'attendance_salary': data['subtotal']['attendance_salary'],
                'increment_arrear': data['subtotal']['increment_arrear'],
                'ot': data['subtotal']['ot'],
                'allowance': data['subtotal']['allowance'],
                'salary_pay': data['subtotal']['salary_pay'],
                'advance': data['subtotal']['advance'],
                'tds': data['subtotal']['tds'],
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
        return self.env.ref('corporate_hr_reports.action_salary_top_sheet_generate_report').report_action(self,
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
            'gross_salary': 0.0,
            'absent_late_deduct': 0.0,
            'attendance_salary': 0.0,
            'increment_arrear': 0.0,
            'ot': 0.0,
            'allowance': 0.0,
            'salary_pay': 0.0,
            'advance': 0.0,
            'tds': 0.0,
            'lunch_contribution': 0.0,
            'total_deduction': 0.0,
            'consolidated': 0.0,
        }
        held_up_salary_records = self.env['salary.details'].search([
            ('company', '=', company_id),
            ('salary_month', '=', salary_month),
            ('salary_held_up', '=', 'held-up'),
            # ('state', '=', 'm_approved')
        ])
        for salary in held_up_salary_records:
            held_up_salaries.append({

                'employee_name': salary.employee.name,
                'gross_salary': salary.gross_salary,
                'absent_late_deduct': salary.absent_late_deduct,
                'attendance_salary': salary.attendance_salary,
                'increment_arrear': salary.increment_arrear,
                'ot': salary.ot,
                'allowance': salary.allowance,
                'salary_pay': salary.salary_pay,
                'advance': salary.advance,
                'tds': salary.tds,
                'lunch_contribution': salary.lunch_contribution,
                'total_deduction': salary.total_deduction,
                'consolidated': salary.consolidated,
            })
        for salary in held_up_salaries:
            for key in sum_held_up_salaries:
                sum_held_up_salaries[key] += salary.get(key, 0.0)
        return held_up_salaries, sum_held_up_salaries
