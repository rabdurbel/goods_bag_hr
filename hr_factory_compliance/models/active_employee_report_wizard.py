# from odoo import api, fields, models, _
# from odoo.exceptions import UserError
#
#
# class EmployeeReportWizard(models.TransientModel):
#     _name = 'employee.report.wizard'
#     _description = 'Employee Report Wizard'
#
#     company_id = fields.Many2one(
#         'res.company',
#         string="Company",
#         required=True,
#         default=lambda self: self.env.company
#     )
#
#     include_inactive = fields.Boolean(string="Include Inactive Employees", default=False)
#
#     date_from = fields.Date(string="From Date", help="Filter by joining date")
#     date_to = fields.Date(string="To Date", help="Filter by joining date")
#
#     def action_generate_report(self):
#         """Generate report based on selected company"""
#
#         if not self.company_id:
#             raise UserError(_("Please select a company!"))
#
#         data = {
#             'company_id': self.company_id.id,
#             'company_name': self.company_id.name,
#             'include_inactive': self.include_inactive,
#             'date_from': self.date_from,
#             'date_to': self.date_to,
#         }
#
#         # Return the report with data
#         return self.env.ref('hr_factory_compliance.action_employee_analysis_report').report_action(
#             self, data=data
#         )
#
#     def action_print_preview(self):
#         """For printing preview"""
#         return self.action_generate_report()

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from collections import defaultdict
from datetime import datetime
import pytz
import base64
import tempfile
import os
import subprocess
import logging

_logger = logging.getLogger(__name__)


class EmployeeReportWizard(models.TransientModel):
    _name = 'employee.report.wizard'
    _description = 'Employee Report Wizard'

    company_id = fields.Many2one('res.company', string="Company", required=True, default=lambda self: self.env.company)
    include_inactive = fields.Boolean(string="Include Inactive Employees", default=False)
    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")

    def action_generate_report(self):
        if not self.company_id:
            raise UserError(_("Please select a company!"))

        # Get filtered employees
        domain = [('company_id', '=', self.company_id.id)]
        if not self.include_inactive:
            domain.append(('active_inactive', '=', 'Active'))
        if self.date_from:
            domain.append(('first_contract_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('first_contract_date', '<=', self.date_to))

        employees = self.env['hr.employee'].search(domain)

        # Current time
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        current_time = datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S')

        # 1. Age Group Count
        age_groups = defaultdict(int)
        for emp in employees:
            group = emp.get_age_group()
            age_groups[group] += 1

        age_order = ['(Blank)', '18Y-20Y', '20Y-23Y', '24Y-25Y', '26Y-30Y',
                     '31Y-35Y', '36Y-40Y', '41Y-45Y', '45Y Above']
        age_group_list = []
        for group in age_order:
            if group in age_groups:
                age_group_list.append({'name': group, 'count': age_groups[group]})

        # 2. Gender Count
        female_count = len(employees.filtered(lambda e: e.gender == 'female'))
        male_count = len(employees.filtered(lambda e: e.gender == 'male'))

        # 3. Department VA/NVA
        dept_data = defaultdict(lambda: {'va': 0, 'nva': 0})
        for emp in employees:
            dept_name = emp.department_id.name if emp.department_id else 'No Department'
            if emp.direct_indriect == 'VA':
                dept_data[dept_name]['va'] += 1
            elif emp.direct_indriect == 'NVA':
                dept_data[dept_name]['nva'] += 1
            else:
                va_depts = ['Accounts and Finance', 'HR and Admin', 'IT',
                            'Management', 'Merchandising', 'Quality Assurance']
                if dept_name in va_depts:
                    dept_data[dept_name]['va'] += 1
                else:
                    dept_data[dept_name]['nva'] += 1

        dept_list = [{'name': dept, 'va': data['va'], 'nva': data['nva']}
                     for dept, data in dept_data.items()]
        dept_list.sort(key=lambda x: x['name'])

        # 4. Employee Type (hr.employee.type)
        emp_type_data = defaultdict(lambda: {'male': 0, 'female': 0})
        for emp in employees:
            emp_type_name = emp.emp_type_id.name if emp.emp_type_id else 'No Type'
            if emp.gender == 'male':
                emp_type_data[emp_type_name]['male'] += 1
            else:
                emp_type_data[emp_type_name]['female'] += 1

        emp_type_list = [{'name': type_name, 'male': data['male'], 'female': data['female'],
                          'total': data['male'] + data['female']}
                         for type_name, data in emp_type_data.items()]
        emp_type_list.sort(key=lambda x: x['name'])

        # 5. Job Age Group
        job_age_groups = defaultdict(lambda: {'male': 0, 'female': 0})
        job_age_order = ['(Blank)', '1.0M-3M', '2.3M-6M', '3.6M-1Y',
                         '1.1Y-1.5Y', '1.5Y-2Y', 'Over 2Y']
        for emp in employees:
            group = emp.job_age_display
            if emp.gender == 'male':
                job_age_groups[group]['male'] += 1
            else:
                job_age_groups[group]['female'] += 1

        job_age_list = []
        for group in job_age_order:
            if group in job_age_groups:
                job_age_list.append({
                    'name': group,
                    'male': job_age_groups[group]['male'],
                    'female': job_age_groups[group]['female'],
                    'total': job_age_groups[group]['male'] + job_age_groups[group]['female']
                })

        # 6. Grade-wise
        grade_data = defaultdict(int)
        grade_order = ['N/A', '1', '2', '3', '4', '5', '6', '7']
        for emp in employees:
            grade_data[emp.employee_grade or 'N/A'] += 1
        grade_list = [{'name': grade, 'count': grade_data[grade]}
                      for grade in grade_order if grade in grade_data]

        # 7. Type-wise (EMS/EMW)
        type_name_data = defaultdict(lambda: {'male': 0, 'female': 0})
        for emp in employees:
            type_name = emp.emp_type_name or 'No Type'
            if emp.gender == 'male':
                type_name_data[type_name]['male'] += 1
            else:
                type_name_data[type_name]['female'] += 1
        type_name_list = [{'name': tname, 'male': data['male'], 'female': data['female'],
                           'total': data['male'] + data['female']}
                          for tname, data in type_name_data.items()]

        # Generate HTML content
        html_content = self._get_html_content(
            self.company_id.name, age_group_list, female_count, male_count,
            len(employees), dept_list, emp_type_list, job_age_list,
            grade_list, type_name_list, self.date_from, self.date_to, current_time
        )

        # Convert HTML to PDF
        pdf_content = self._convert_html_to_pdf(html_content)

        if pdf_content:
            # Return PDF as download
            return {
                'type': 'ir.actions.act_url',
                'url': '/web/content/?model=employee.report.wizard&id=%s&field=report_pdf&filename=employee_report.pdf&download=true' % self.id,
                'target': 'self',
            }
        else:
            raise UserError(_("Failed to generate PDF. Please check wkhtmltopdf installation."))

    def _get_html_content(self, company_name, age_groups, female_count, male_count,
                          total_count, departments, emp_types, job_age_groups,
                          grades, type_names, date_from, date_to, current_time):

        # Build age groups table
        age_table = ""
        for group in age_groups:
            age_table += """
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                </tr>
            """ % (group['name'], group['count'])

        # Build departments table
        dept_table = ""
        for dept in departments:
            dept_table += """
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                </tr>
            """ % (dept['name'], dept['va'], dept['nva'], dept['va'] + dept['nva'])

        # Build employee types table
        etype_table = ""
        for etype in emp_types:
            etype_table += """
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                </tr>
            """ % (etype['name'], etype['male'], etype['female'], etype['total'])

        # Build job age table
        job_age_table = ""
        for job in job_age_groups:
            job_age_table += """
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                </tr>
            """ % (job['name'], job['male'], job['female'], job['total'])

        # Build grade table
        grade_table = ""
        for grade in grades:
            grade_table += """
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                </tr>
            """ % (grade['name'], grade['count'])

        # Build type name table
        type_table = ""
        for tname in type_names:
            type_table += """
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">%s</td>
                </tr>
            """ % (tname['name'], tname['male'], tname['female'], tname['total'])

        date_range = ""
        if date_from or date_to:
            date_range = "<p style='margin: 5px 0;'>Period: "
            if date_from:
                date_range += "From %s " % date_from
            if date_to:
                date_range += "To %s" % date_to
            date_range += "</p>"

        # Full HTML
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Employee Analysis Report</title>
            <meta charset="utf-8">
            <style>
                @page {
                    size: A4;
                    margin: 15mm;
                }
                body { 
                    font-family: 'DejaVu Sans', Arial, sans-serif; 
                    margin: 0;
                    padding: 20px;
                    font-size: 12px;
                }
                .header { text-align: center; margin-bottom: 20px; }
                .title { color: #2c3e50; margin-bottom: 5px; font-size: 18px; }
                .subtitle { color: #7f8c8d; margin-top: 0; font-size: 14px; }
                .section-title { 
                    background-color: #3498db; 
                    color: white; 
                    padding: 6px; 
                    margin-top: 15px;
                    margin-bottom: 10px;
                    font-size: 14px;
                }
                .table { 
                    width: 100%%; 
                    border-collapse: collapse; 
                    margin-bottom: 15px;
                    font-size: 11px;
                }
                .table th { 
                    background-color: #ecf0f1; 
                    padding: 6px; 
                    border: 1px solid #ddd;
                    font-weight: bold;
                }
                .table td { 
                    padding: 6px; 
                    border: 1px solid #ddd;
                }
                .footer { 
                    text-align: center; 
                    margin-top: 20px; 
                    color: #7f8c8d; 
                    font-size: 9px;
                    position: fixed;
                    bottom: 0;
                    width: 100%%;
                }
                hr { border: 1px solid #ddd; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2 class="title">Active Employee Headcount Report</h2>
                <h3 class="subtitle">Company: %s</h3>
                %s
                <hr style="border: 2px solid #3498db;">
            </div>

            <div class="section-title">1. Headcount by Age Group</div>
            <table class="table">
                <thead>
                    <tr><th>Age Group</th><th>Headcount</th></tr>
                </thead>
                <tbody>%s</tbody>
                <tfoot><tr style="background-color:#ecf0f1; font-weight:bold;"><td>Total</td><td style="text-align:right;">%s</td></tr></tfoot>
            </table>

            <div class="section-title" style="background-color:#2ecc71;">2. Headcount by Gender</div>
            <table class="table" style="width:40%%;">
                <thead><tr><th>Gender</th><th>Headcount</th></tr></thead>
                <tbody>
                    <tr><td>Female</td><td style="text-align:right;">%s</td></tr>
                    <tr><td>Male</td><td style="text-align:right;">%s</td></tr>
                </tbody>
            </table>

            <div class="section-title" style="background-color:#e67e22;">3. Headcount by Department (VA/NVA)</div>
            <table class="table">
                <thead><tr><th>Department</th><th>VA</th><th>NVA</th><th>Total</th></tr></thead>
                <tbody>%s</tbody>
            </table>

            <div class="section-title" style="background-color:#9b59b6;">4. Headcount by Employee Type</div>
            <table class="table">
                <thead><tr><th>Employee Type</th><th>Male</th><th>Female</th><th>Total</th></tr></thead>
                <tbody>%s</tbody>
            </table>

            <div class="section-title" style="background-color:#1abc9c;">5. Headcount by Job Age</div>
            <table class="table">
                <thead><tr><th>Job Age Group</th><th>Male</th><th>Female</th><th>Total</th></tr></thead>
                <tbody>%s</tbody>
            </table>

            <div class="section-title" style="background-color:#e74c3c;">6. Headcount by Grade</div>
            <table class="table" style="width:40%%;">
                <thead><tr><th>Grade</th><th>Headcount</th></tr></thead>
                <tbody>%s</tbody>
            </table>

            <div class="section-title" style="background-color:#f39c12;">7. Headcount by Type (EMS/EMW)</div>
            <table class="table" style="width:60%%;">
                <thead><tr><th>Type</th><th>Male</th><th>Female</th><th>Total</th></tr></thead>
                <tbody>%s</tbody>
            </table>

            <div class="footer">
                <hr>
                <p>Generated on: %s</p>
            </div>
        </body>
        </html>
        """ % (company_name, date_range, age_table, total_count, female_count, male_count,
               dept_table, etype_table, job_age_table, grade_table, type_table, current_time)

        return html

    def _convert_html_to_pdf(self, html_content):
        """Convert HTML to PDF using wkhtmltopdf"""
        try:
            # Create temporary files
            with tempfile.NamedTemporaryFile(suffix='.html', delete=False) as html_file:
                html_file.write(html_content.encode('utf-8'))
                html_path = html_file.name

            pdf_path = html_path.replace('.html', '.pdf')

            # Find wkhtmltopdf path
            wkhtmltopdf_paths = [
                '/usr/bin/wkhtmltopdf',
                '/usr/local/bin/wkhtmltopdf',
                'C:\\Program Files\\wkhtmltopdf\\bin\\wkhtmltopdf.exe',
            ]

            wkhtmltopdf = None
            for path in wkhtmltopdf_paths:
                if os.path.exists(path):
                    wkhtmltopdf = path
                    break

            if not wkhtmltopdf:
                _logger.error("wkhtmltopdf not found")
                # Fallback: return HTML as text
                self.write({
                    'report_pdf': base64.b64encode(html_content.encode('utf-8')),
                    'filename': 'employee_report.pdf'
                })
                return True

            # Convert HTML to PDF
            cmd = [wkhtmltopdf, '--page-size', 'A4', '--orientation', 'Portrait',
                   '--margin-top', '15mm', '--margin-bottom', '15mm',
                   '--margin-left', '10mm', '--margin-right', '10mm',
                   '--enable-local-file-access', html_path, pdf_path]

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode == 0 and os.path.exists(pdf_path):
                with open(pdf_path, 'rb') as pdf_file:
                    pdf_content = pdf_file.read()

                # Store PDF in binary field
                self.write({
                    'report_pdf': base64.b64encode(pdf_content),
                    'filename': 'employee_report.pdf'
                })

                # Cleanup temp files
                os.unlink(html_path)
                os.unlink(pdf_path)

                return True
            else:
                _logger.error("wkhtmltopdf error: %s" % result.stderr)
                return False

        except Exception as e:
            _logger.error("PDF conversion error: %s" % str(e))
            return False

    report_pdf = fields.Binary(string="Report PDF", attachment=True)
    filename = fields.Char(string="Filename", default="employee_report.pdf")