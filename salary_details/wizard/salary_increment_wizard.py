# initial_employment_date

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime
from dateutil.relativedelta import relativedelta
import io
import base64
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import logging

_logger = logging.getLogger(__name__)


class SalaryIncrementWizard(models.TransientModel):
    _name = 'salary.increment.wizard'
    _description = 'Salary Increment Report Wizard'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # Disable record rules for this model
    _check_company_auto = False

    year = fields.Selection([(str(y), str(y)) for y in range(2020, datetime.now().year + 10)],
                            string="Year", required=True, default=str(datetime.now().year))
    cost_center_id = fields.Many2one('res.company', string="Cost Center", required=True,
                                     help="Select cost center to filter employees by their contract cost center")
    effective_date = fields.Date(string="Effective Date", required=True,
                                 default=fields.Date.today())
    report_data = fields.Binary(string="Report Data", readonly=True)
    report_filename = fields.Char(string="Report Filename", readonly=True)

    def action_generate_report(self):
        """Generate and download the increment report in Excel format"""
        self.ensure_one()

        try:
            # Get the increment report data
            report_lines = self._get_increment_report_data()

            if not report_lines:
                raise UserError(_('No employees found for the selected cost center!'))

            # Generate Excel report
            excel_data = self._generate_excel_report(report_lines)

            # Store the report data
            self.write({
                'report_data': base64.b64encode(excel_data),
                'report_filename': f'Salary_Increment_Report_{self.year}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
            })

            # Return action to download the report
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/salary.increment.wizard/{self.id}/report_data/{self.report_filename}?download=true',
                'target': 'self',
            }
        except UserError:
            raise
        except Exception as e:
            _logger.error(f"Error generating report: {str(e)}")
            raise UserError(_(f'Error generating report: {str(e)}'))

    def _get_increment_report_data(self):
        """Fetch employee data from contracts with matching cost center"""
        report_lines = []

        # Use sudo to bypass security rules
        Contract = self.env['hr.contract'].sudo()
        Employee = self.env['hr.employee'].sudo()

        # Find all active contracts with the selected cost center
        contracts = Contract.search([
            ('cost_center', '=', self.cost_center_id.id),
            ('state', '=', 'open')
        ])

        if not contracts:
            return report_lines

        # Calculate the calculation date (December 31st of previous year)
        try:
            current_year = int(self.year)
        except (ValueError, TypeError):
            current_year = datetime.now().year

        # Service length calculation date is December 31st of previous year
        calculation_date = datetime(current_year - 1, 12, 31).date()

        sl = 1
        for contract in contracts:
            try:
                employee = contract.employee_id
                if not employee or not employee.active:
                    continue

                # Get cost center name
                cost_center_name = contract.cost_center.name if contract.cost_center else ''

                # Get joining date
                joining_date = employee.initial_employment_date
                if not joining_date and employee.create_date:
                    joining_date = employee.create_date.date()

                # Calculate service length up to December 31st of previous year
                if joining_date:
                    service_length = self._calculate_service_length(joining_date, calculation_date)
                else:
                    service_length = {'years': 0, 'months': 0, 'days': 0}

                # Get last promotion date from salary increment
                last_promotion = self._get_last_promotion_date(employee.id)

                # Get previous increment amount
                last_increment = self._get_last_increment(employee.id)

                # Calculate increment amount (10% by default)
                present_salary = contract.wage
                increment_amount = self._calculate_increment_amount(employee.id, present_salary)

                # Calculate new salary
                new_salary = present_salary + increment_amount

                # Get promotion status
                promotion_status = self._get_promotion_status(employee.id)

                # Calculate percentage
                percentage = (increment_amount / present_salary * 100) if present_salary else 0

                # Get department name
                department_name = employee.department_id.name if employee.department_id else ''

                # Get job name
                job_name = employee.job_id.name if employee.job_id else ''

                report_lines.append({
                    'sl': sl,
                    'employee_code': employee.identification_id or '',
                    'employee_name': employee.name or '',
                    'designation': job_name,
                    'department': department_name,
                    'cost_center': cost_center_name,
                    'date_of_joining': joining_date,
                    'service_length_years': service_length['years'],
                    'service_length_months': service_length['months'],
                    'service_length_days': service_length['days'],
                    'last_promoted_date': last_promotion,
                    'present_salary': present_salary,
                    'last_increment_amount': last_increment,
                    'increment_amount': increment_amount,
                    'new_salary': new_salary,
                    'promotion_status': promotion_status,
                    'remarks': self._get_remarks(promotion_status),
                    'percentage': percentage,
                    'effective_date': self.effective_date,
                    'employee_id': employee.id,
                })
                sl += 1

            except Exception as e:
                _logger.error(f"Error processing employee {contract.employee_id.name}: {str(e)}")
                continue

        return report_lines

    def _get_last_promotion_date(self, employee_id):
        """Get last promotion date from salary increment"""
        try:
            SalaryIncrement = self.env['salary.increment'].sudo()
            promotions = SalaryIncrement.search([
                ('employee_id', '=', employee_id),
                ('promotion_status', 'in', ['promotion', 'promotion-increment']),
                ('state', '=', 'confirm')
            ], order='effective_date desc', limit=1)

            return promotions.effective_date if promotions else False
        except:
            return False

    def _get_last_increment(self, employee_id):
        """Get last increment amount"""
        try:
            SalaryIncrement = self.env['salary.increment'].sudo()
            last_increment = SalaryIncrement.search([
                ('employee_id', '=', employee_id),
                ('state', '=', 'confirm')
            ], order='effective_date desc', limit=1)

            return last_increment.increment_amount if last_increment else 0.0
        except:
            return 0.0

    def _calculate_increment_amount(self, employee_id, present_salary):
        """Calculate increment amount"""
        try:
            # Check if there's already a draft increment for this period
            SalaryIncrement = self.env['salary.increment'].sudo()
            existing_increment = SalaryIncrement.search([
                ('employee_id', '=', employee_id),
                ('effective_date', '=', self.effective_date),
                ('state', '=', 'draft')
            ], limit=1)

            if existing_increment:
                return existing_increment.increment_amount

            # Default 10% increment
            increment_percentage = 10
            return (present_salary * increment_percentage) / 100
        except:
            return present_salary * 0.10

    def _get_promotion_status(self, employee_id):
        """Get promotion status"""
        try:
            SalaryIncrement = self.env['salary.increment'].sudo()
            existing_promotion = SalaryIncrement.search([
                ('employee_id', '=', employee_id),
                ('effective_date', '=', self.effective_date),
                ('promotion_status', 'in', ['promotion', 'promotion-increment'])
            ], limit=1)

            if existing_promotion:
                return dict(existing_promotion._fields['promotion_status'].selection).get(
                    existing_promotion.promotion_status)

            return 'Increment'
        except:
            return 'Increment'

    def _calculate_service_length(self, join_date, end_date):
        """Calculate years, months, days of service"""
        if not join_date:
            return {'years': 0, 'months': 0, 'days': 0}

        if isinstance(join_date, str):
            join_date = fields.Date.from_string(join_date)
        if isinstance(end_date, str):
            end_date = fields.Date.from_string(end_date)

        if hasattr(join_date, 'date'):
            join_date = join_date.date()
        if hasattr(end_date, 'date'):
            end_date = end_date.date()

        delta = relativedelta(end_date, join_date)
        return {
            'years': delta.years,
            'months': delta.months,
            'days': delta.days
        }

    def _get_remarks(self, promotion_status):
        """Get remarks based on promotion status"""
        if promotion_status == 'Promotion':
            return 'Promotion Recommended'
        elif promotion_status == 'Promotion-Increment':
            return 'Promotion with Increment'
        elif promotion_status == 'Increment':
            return 'Regular Increment'
        else:
            return 'No Change'

    def _generate_excel_report(self, report_lines):
        """Generate Excel report"""
        workbook = Workbook()

        # Get active sheet
        ws = workbook.active
        ws.title = "BAY Group Incr & Enha"

        # Define colors
        HEADER_BG = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        SUBHEADER_BG = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
        TITLE_BG = PatternFill(start_color="1A3B5C", end_color="1A3B5C", fill_type="solid")
        TOTAL_BG = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
        ODD_ROW_BG = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
        EVEN_ROW_BG = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

        # Define fonts
        header_font = Font(bold=True, size=10, color="FFFFFF")
        title_font = Font(bold=True, size=14, color="FFFFFF")
        subheader_font = Font(bold=True, size=11, color="000000")
        total_font = Font(bold=True, size=10, color="000000")
        normal_font = Font(size=9)
        bold_font = Font(bold=True, size=9)

        # Define alignments
        center_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        left_alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
        right_alignment = Alignment(horizontal='right', vertical='center', wrap_text=True)

        # Define borders
        thin_border = Border(
            left=Side(style='thin', color="000000"),
            right=Side(style='thin', color="000000"),
            top=Side(style='thin', color="000000"),
            bottom=Side(style='thin', color="000000")
        )

        thick_border = Border(
            left=Side(style='medium', color="000000"),
            right=Side(style='medium', color="000000"),
            top=Side(style='medium', color="000000"),
            bottom=Side(style='medium', color="000000")
        )

        # Get the year
        try:
            current_year = int(self.year)
        except (ValueError, TypeError):
            current_year = datetime.now().year

        previous_year = current_year - 1
        next_year = current_year + 1
        calculation_year = previous_year

        # Get cost center name
        cost_center_name = self.cost_center_id.name if self.cost_center_id else ''

        # Header section
        ws.merge_cells('A1:S1')
        cell_a1 = ws['A1']
        cell_a1.value = f"{cost_center_name}"
        cell_a1.font = title_font
        cell_a1.alignment = center_alignment
        cell_a1.fill = TITLE_BG
        cell_a1.border = thick_border

        # Row 2: Title
        ws.merge_cells('A2:S2')
        cell_a2 = ws['A2']
        cell_a2.value = f"Increment and Promotion Proposal for the Year End 31st December {previous_year} with effect from 1st January {current_year}"
        cell_a2.font = subheader_font
        cell_a2.alignment = center_alignment
        cell_a2.fill = SUBHEADER_BG
        cell_a2.border = thick_border

        # Row 3: Date
        ws.merge_cells('R3:S3')
        cell_r3 = ws['R3']
        cell_r3.value = f"Date: {datetime.now().strftime('%d/%m/%Y')}"
        cell_r3.font = normal_font
        cell_r3.alignment = right_alignment
        cell_r3.border = thin_border

        # Row 4: Year, Effective Date, Cost Center
        ws.merge_cells('A4:B4')
        cell_a4 = ws['A4']
        cell_a4.value = f"Year: {current_year}"
        cell_a4.font = normal_font
        cell_a4.alignment = left_alignment
        cell_a4.border = thin_border

        ws.merge_cells('C4:D4')
        cell_c4 = ws['C4']
        cell_c4.value = f"Effective Date: {self.effective_date}"
        cell_c4.font = normal_font
        cell_c4.alignment = left_alignment
        cell_c4.border = thin_border

        ws.merge_cells('E4:F4')
        cell_e4 = ws['E4']
        cell_e4.value = f"Cost Center: {cost_center_name}"
        cell_e4.font = normal_font
        cell_e4.alignment = left_alignment
        cell_e4.border = thin_border

        # Row 5: Reference
        ws.merge_cells('A5:S5')
        cell_a5 = ws['A5']
        cell_a5.value = f"BG/HO/Inc.-{current_year} (P-1)"
        cell_a5.alignment = center_alignment
        cell_a5.font = bold_font
        cell_a5.fill = SUBHEADER_BG
        cell_a5.border = thin_border

        # Row 6: Main Headers
        headers_row1 = [
            ('A6', 'A6', 'SL.'),
            ('B6', 'B6', 'Name'),
            ('C6', 'C6', 'Designation'),
            ('D6', 'D6', 'Department'),
            ('E6', 'E6', 'Cost Center'),
            ('F6', 'F6', 'Date of\nJoining'),
            ('G6', 'G6', 'Last Date of\nPromotion'),
            ('H6', 'J6', f'Service Length\nupto 31.12.{calculation_year}'),
            ('K6', 'K6', f'Present Gross\nSalary as on\nDec.{previous_year})'),
            ('L6', 'L6', f'Previous\nIncrement\n{previous_year}'),
            ('M6', 'M6', f'Increment for\n{current_year}'),
            ('N6', 'N6', 'FB/ PP/\nEnhanced\nAmount'),
            ('O6', 'O6', f'New Salary\non {current_year}'),
            ('P6', 'P6', f'Increased Amount\nas per pay scale\nfor {current_year}'),
            ('Q6', 'Q6', 'Promotion Proposal\n(If applicable) /\nRemarks'),
            ('R6', 'R6', '%'),
            ('S6', 'S6', 'Remarks')
        ]

        # Write first level headers
        for start_cell, end_cell, header_text in headers_row1:
            if start_cell == end_cell:
                cell = ws[start_cell]
                cell.value = header_text
                cell.font = header_font
                cell.alignment = center_alignment
                cell.border = thin_border
                cell.fill = HEADER_BG
            else:
                ws.merge_cells(f'{start_cell}:{end_cell}')
                cell = ws[start_cell]
                cell.value = header_text
                cell.font = header_font
                cell.alignment = center_alignment
                cell.border = thin_border
                cell.fill = HEADER_BG

        # Row 7: Sub-headers for Service Length
        sub_headers = [
            ('H7', 'H7', 'Y'),
            ('I7', 'I7', 'M'),
            ('J7', 'J7', 'D')
        ]

        for start_cell, end_cell, header_text in sub_headers:
            cell = ws[start_cell]
            cell.value = header_text
            cell.font = header_font
            cell.alignment = center_alignment
            cell.border = thin_border
            cell.fill = HEADER_BG

        # Write data rows
        total_present_salary = 0.0
        total_last_increment = 0.0
        total_increment_amount = 0.0
        total_new_salary = 0.0

        start_row = 8

        for idx, line in enumerate(report_lines, start=1):
            row_num = start_row + (idx - 1)

            # Alternate row colors
            row_fill = EVEN_ROW_BG if idx % 2 == 0 else ODD_ROW_BG

            # Format date of joining
            doj_value = line['date_of_joining']
            if doj_value:
                if isinstance(doj_value, str):
                    try:
                        doj_value = datetime.strptime(doj_value, '%Y-%m-%d').date()
                    except:
                        doj_value = 'N/A'
            else:
                doj_value = 'N/A'

            # Format last promotion date
            last_promo_value = line['last_promoted_date']
            if last_promo_value:
                if isinstance(last_promo_value, str):
                    try:
                        last_promo_value = datetime.strptime(last_promo_value, '%Y-%m-%d').date()
                    except:
                        last_promo_value = 'N/A'
            else:
                last_promo_value = 'N/A'

            # Column mapping
            data = [
                (1, idx, center_alignment, False),  # SL
                (2, line['employee_name'], left_alignment, False),  # Name
                (3, line['designation'], left_alignment, False),  # Designation
                (4, line['department'], left_alignment, False),  # Department
                (5, line.get('cost_center', ''), left_alignment, False),  # Cost Center
                (6, doj_value, center_alignment, True),  # Date of Joining
                (7, last_promo_value, center_alignment, True),  # Last Date of Promotion
                (8, line['service_length_years'], center_alignment, False),  # Y
                (9, line['service_length_months'], center_alignment, False),  # M
                (10, line['service_length_days'], center_alignment, False),  # D
                (11, float(line['present_salary']), right_alignment, False),  # Present Gross Salary
                (12, float(line['last_increment_amount']), right_alignment, False),  # Previous Increment
                (13, '', right_alignment, False),  # Increment for (Empty)
                (14, '', center_alignment, False),  # FB/PP/Enhanced Amount
                (15, '', right_alignment, False),  # New Salary (Empty)
                (16, '', right_alignment, False),  # Increased Amount (Empty)
                (17, '', center_alignment, False),  # Promotion Status (Empty)
                (18, '', center_alignment, False),  # Percentage (Empty)
                (19, '', left_alignment, False),  # Remarks (Empty)
            ]

            # # Column mapping
            # data = [
            #     (1, idx, center_alignment, False),
            #     (2, line['employee_name'], left_alignment, False),
            #     (3, line['designation'], left_alignment, False),
            #     (4, line['department'], left_alignment, False),
            #     (5, line.get('cost_center', ''), left_alignment, False),
            #     (6, doj_value, center_alignment, True),
            #     (7, last_promo_value, center_alignment, True),
            #     (8, line['service_length_years'], center_alignment, False),
            #     (9, line['service_length_months'], center_alignment, False),
            #     (10, line['service_length_days'], center_alignment, False),
            #     (11, float(line['present_salary']), right_alignment, False),
            #     (12, float(line['last_increment_amount']), right_alignment, False),
            #     # (13, float(line['increment_amount']), right_alignment, False),
            #     # (14, '-', center_alignment, False),
            #     # (15, float(line['new_salary']), right_alignment, False),
            #     # (16, float(line['new_salary']) - float(line['present_salary']), right_alignment, False),
            #     # (17, line['promotion_status'], center_alignment, False),
            #     # (18, round(float(line['percentage']), 2), center_alignment, False),
            #     # (19, line['remarks'], left_alignment, False),
            #     (13, right_alignment, False),
            #     (14,  center_alignment, False),
            #     (15,  right_alignment, False),
            #     (16, right_alignment, False),
            #     (17,  center_alignment, False),
            #     (18,  center_alignment, False),
            #     (19,  left_alignment, False),
            # ]

            for col_num, value, alignment, is_date in data:
                cell = ws.cell(row=row_num, column=col_num)
                cell.value = value
                cell.alignment = alignment
                cell.border = thin_border
                cell.fill = row_fill
                cell.font = normal_font
                if isinstance(value, float):
                    cell.number_format = '#,##0.00'
                elif is_date and value != 'N/A' and value:
                    cell.number_format = 'yyyy-mm-dd'

            # Accumulate totals
            total_present_salary += float(line['present_salary'])
            total_last_increment += float(line['last_increment_amount'])
            total_increment_amount += float(line['increment_amount'])
            total_new_salary += float(line['new_salary'])

        # Write total row
        if report_lines:
            total_row = start_row + len(report_lines)

            total_data = [
                (10, "Total (in TK)", right_alignment),
                (11, total_present_salary, right_alignment),
                (12, total_last_increment, right_alignment),
                # (13, total_increment_amount, right_alignment),
                # (15, total_new_salary, right_alignment),
                # (13,'',  right_alignment),
                # (15,'', right_alignment),
            ]

            for col_num, value, alignment in total_data:
                cell = ws.cell(row=total_row, column=col_num)
                cell.value = value
                cell.alignment = alignment
                cell.border = thick_border
                cell.fill = TOTAL_BG
                cell.font = total_font if col_num == 10 else bold_font
                if isinstance(value, float):
                    cell.number_format = '#,##0.00'

            # Overall percentage
            if total_present_salary > 0:
                overall_percentage = (total_increment_amount / total_present_salary * 100)
                cell = ws.cell(row=total_row, column=18)
                # cell.value = round(overall_percentage, 2)
                cell.alignment = center_alignment
                cell.border = thick_border
                cell.fill = TOTAL_BG
                cell.font = bold_font

        # Merge and format Service Length header
        ws.merge_cells('H6:J6')
        service_header_cell = ws['H6']
        service_header_cell.value = f'Service Length\nupto 31.12.{calculation_year}'
        service_header_cell.font = header_font
        service_header_cell.alignment = center_alignment
        service_header_cell.border = thin_border
        service_header_cell.fill = HEADER_BG

        # Freeze panes
        ws.freeze_panes = 'A8'

        # Set column widths
        column_widths = {
            'A': 6, 'B': 25, 'C': 20, 'D': 18, 'E': 18,
            'F': 12, 'G': 15, 'H': 8, 'I': 8, 'J': 8,
            'K': 15, 'L': 15, 'M': 15, 'N': 10, 'O': 15,
            'P': 15, 'Q': 20, 'R': 10, 'S': 20
        }

        for col, width in column_widths.items():
            ws.column_dimensions[col].width = width

        # Set row heights
        ws.row_dimensions[6].height = 50
        ws.row_dimensions[7].height = 25
        for row in range(start_row, start_row + len(report_lines)):
            ws.row_dimensions[row].height = 25

        # Save workbook
        output = io.BytesIO()
        workbook.save(output)
        output.seek(0)

        return output.read()

    def action_create_increments(self):
        """Create salary increment records from the report"""
        report_lines = self._get_increment_report_data()

        created_count = 0
        for line in report_lines:
            try:
                # Check if increment already exists for this period
                SalaryIncrement = self.env['salary.increment'].sudo()
                existing = SalaryIncrement.search([
                    ('employee_id', '=', line['employee_id']),
                    ('effective_date', '=', self.effective_date)
                ], limit=1)

                if not existing:
                    # Create new salary increment
                    promotion_status = 'increment'
                    if line['promotion_status'] == 'Promotion':
                        promotion_status = 'promotion'
                    elif line['promotion_status'] == 'Promotion-Increment':
                        promotion_status = 'promotion-increment'

                    SalaryIncrement.create({
                        'employee_id': line['employee_id'],
                        'increment_amount': line['increment_amount'],
                        'salary': line['new_salary'],
                        'previous_salary': line['present_salary'],
                        'effective_date': self.effective_date,
                        'applied_date': fields.Date.today(),
                        'promotion_status': promotion_status,
                        'state': 'draft'
                    })
                    created_count += 1
            except Exception as e:
                _logger.error(f"Error creating increment for {line['employee_name']}: {str(e)}")
                continue

        if created_count:
            raise UserError(_(f'{created_count} salary increment records have been created successfully!'))
        else:
            raise UserError(_('No new salary increment records were created. They may already exist for this period.'))
