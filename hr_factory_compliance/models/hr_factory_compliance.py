# -*- coding: utf-8 -*-

import logging

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from datetime import date

_logger = logging.getLogger(__name__)
import re
from odoo.exceptions import ValidationError

class HrFactoryCompliance(models.Model):
    _inherit = 'hr.employee'

    empployee_id = fields.Char(string="Employee ID")

    emp_type_name = fields.Selection([('ems', 'EMS'),('emw','EMW')],string="Type"
    )

    direct_indriect = fields.Selection([('NVA','NVA'),('VA','VA')],string="Direct /Indirect")
    active_inactive = fields.Selection([('Active','Active'),('Inactive','Inactive')],string="Active/Inactive")

    employee_grade = fields.Selection([('N/A','N/A'),('1','1'),('2','2'),('3','3'),('4','4'),('5','5'),('6','6'),('7','7')],string="Grade", defautl="N/A")


    section_id = fields.Many2one(
        'hr.section',
        string="Section")

    line_id = fields.Many2one(
        'hr.line',
        string="Line")

    process_id = fields.Many2one(
        'hr.process.name',
        string="Process")


    village = fields.Char(string='গ্রাম')
    post_office = fields.Char(string='পোস্ট')
    house_no = fields.Char(string='খানা')
    district = fields.Char(string='জেলা')

    permanent_street = fields.Char(string='স্থায়ী ঠিকানা')

    # Computed fields for report
    age = fields.Integer(string='Age', compute='_compute_age', store=True)
    job_age_months = fields.Integer(string='Job Age (Months)', compute='_compute_job_age', store=True)
    job_age_display = fields.Char(string='Job Age Group', compute='_compute_job_age_display')
    emp_type_id = fields.Many2one('hr.employee.type', string="Employee Type")

    @api.depends('birthday')
    def _compute_age(self):
        for employee in self:
            if employee.birthday:
                today = date.today()
                employee.age = today.year - employee.birthday.year
                if today.month < employee.birthday.month or (
                        today.month == employee.birthday.month and today.day < employee.birthday.day):
                    employee.age -= 1
            else:
                employee.age = 0

    @api.depends('initial_employment_date')
    def _compute_job_age(self):
        for employee in self:
            if employee.initial_employment_date:
                delta = relativedelta(date.today(), employee.initial_employment_date)
                employee.job_age_months = delta.years * 12 + delta.months
            else:
                employee.job_age_months = 0

    @api.depends('job_age_months')
    def _compute_job_age_display(self):
        for employee in self:
            months = employee.job_age_months
            if months == 0:
                employee.job_age_display = '(Blank)'
            elif months <= 3:
                employee.job_age_display = '1.0M-3M'
            elif months <= 6:
                employee.job_age_display = '2.3M-6M'
            elif months <= 12:
                employee.job_age_display = '3.6M-1Y'
            elif months <= 18:
                employee.job_age_display = '1.1Y-1.5Y'
            elif months <= 24:
                employee.job_age_display = '1.5Y-2Y'
            else:
                employee.job_age_display = 'Over 2Y'

    def get_age_group(self):
        age = self.age
        if age <= 0 or not age:
            return '(Blank)'
        elif 18 <= age <= 20:
            return '18Y-20Y'
        elif 21 <= age <= 23:
            return '20Y-23Y'
        elif 24 <= age <= 25:
            return '24Y-25Y'
        elif 26 <= age <= 30:
            return '26Y-30Y'
        elif 31 <= age <= 35:
            return '31Y-35Y'
        elif 36 <= age <= 40:
            return '36Y-40Y'
        elif 41 <= age <= 45:
            return '41Y-45Y'
        else:
            return '45Y Above'

    @api.model
    def create(self, vals):
        # 1️⃣ Respect Excel / CSV import
        if vals.get('employee_id_serial'):
            # ইম্পোর্টের পর সিকোয়েন্স আপডেট করুন
            imported_serial = vals.get('employee_id_serial')
            self._update_sequences_after_import(imported_serial, vals)
            return super().create(vals)

        # 2️⃣ Get company
        company = None
        company_id = vals.get('company_id')
        if company_id:
            company = self.env['res.company'].browse(company_id)
        else:
            company = self.env.company

        # 3️⃣ Good Bags কোম্পানির জন্য বিশেষ সিকোয়েন্স
        if company and company.name == 'Good Bags & Accessories Ltd.(Worker)':
            emp_type_name = vals.get('emp_type_name')

            if emp_type_name == 'ems':
                serial = self.env['ir.sequence'].next_by_code('employee.factory.ems.serial')
                if serial:
                    vals['employee_id_serial'] = serial
                    _logger.info("Good Bags EMS serial: %s", serial)

            elif emp_type_name == 'emw':
                serial = self.env['ir.sequence'].next_by_code('employee.factory.emw.serial')
                if serial:
                    vals['employee_id_serial'] = serial
                    _logger.info("Good Bags EMW serial: %s", serial)

            return super().create(vals)

        # 4️⃣ অন্য সব কোম্পানি - সবাই একই BAY সিরিয়াল সিকোয়েন্স ব্যবহার করবে
        else:
            # BAY সিরিয়ালের জন্য আলাদা সিকোয়েন্স কোড
            sequence_code = 'employee.other.companies.serial'

            # এই সিকোয়েন্স এক্সিস্ট করে কিনা চেক করুন
            sequence = self.env['ir.sequence'].search([('code', '=', sequence_code)], limit=1)

            if not sequence:
                # সিকোয়েন্স না থাকলে ক্রিয়েট করুন - number_next শুধু সংখ্যা হবে
                max_bay = self._get_max_bay_serial_from_db()
                sequence = self.env['ir.sequence'].create({
                    'name': 'Other Companies Serial (BAY format)',
                    'code': sequence_code,
                    'prefix': 'BAY',
                    'padding': 4,
                    'number_next': max_bay + 1,
                    'number_increment': 1,
                    'company_id': False,
                })
                _logger.info("Created new sequence with next: %s", max_bay + 1)

            # সিকোয়েন্স থেকে পরবর্তী নম্বর নিন
            next_number = sequence.next_by_id()
            _logger.info("Raw next_number from sequence: %s", next_number)

            # next_number থেকে শুধু সংখ্যা অংশ বের করুন
            import re
            match = re.search(r'\d+', str(next_number))
            if match:
                number_part = int(match.group())
                # BAY ফরম্যাটে সিরিয়াল তৈরি করুন (BAY3569)
                vals['employee_id_serial'] = f"BAY{number_part:04d}"
            else:
                # সংখ্যা না পেলে ফলব্যাক
                vals['employee_id_serial'] = str(next_number)

            _logger.info("Generated BAY serial for %s: %s", company.name, vals['employee_id_serial'])

            return super().create(vals)

    def _get_max_bay_serial_from_db(self):
        """ডাটাবেস থেকে সর্বোচ্চ BAY সিরিয়াল খুঁজুন"""
        try:
            query = """
                    SELECT MAX(
                        CAST(
                            SUBSTRING(employee_id_serial FROM 4) AS INTEGER
                        )
                    )
                    FROM hr_employee
                    WHERE employee_id_serial LIKE 'BAY%'
                    AND employee_id_serial ~ '^BAY[0-9]+$'
                """
            self.env.cr.execute(query)
            result = self.env.cr.fetchone()

            max_serial = result[0] if result and result[0] else 0
            _logger.info("Current max BAY serial in DB: %s", max_serial)
            return max_serial

        except Exception as e:
            _logger.error("Error getting max BAY serial: %s", str(e))
            return 0

    def _update_sequences_after_import(self, imported_serial, vals):
        """ইম্পোর্টের পর সিকোয়েন্স আপডেট করুন"""
        try:
            # কোম্পানি চেক করুন
            company = None
            company_id = vals.get('company_id')
            if company_id:
                company = self.env['res.company'].browse(company_id)
            else:
                company = self.env.company

            # Good Bags কোম্পানি
            if company and company.name == 'Good Bags & Accessories Ltd.(Worker)':
                emp_type_name = vals.get('emp_type_name')

                import re
                match = re.search(r'\d+', str(imported_serial))
                if match:
                    serial_num = int(match.group())

                    if emp_type_name == 'ems':
                        self._update_single_sequence('employee.factory.ems.serial', serial_num)
                    elif emp_type_name == 'emw':
                        self._update_single_sequence('employee.factory.emw.serial', serial_num)
                    _logger.info("Updated Good Bags sequence: %s", serial_num)

            # অন্য কোম্পানি - BAY সিরিয়াল আপডেট
            else:
                if str(imported_serial).startswith('BAY'):
                    import re
                    match = re.search(r'\d+', str(imported_serial))
                    if match:
                        serial_num = int(match.group())
                        self._update_single_sequence('employee.other.companies.serial', serial_num)
                        _logger.info("Updated BAY serial from import: %s", serial_num)

        except Exception as e:
            _logger.error("Error updating sequences after import: %s", str(e))

    def _update_single_sequence(self, sequence_code, serial_num):
        """একটি সিকোয়েন্স আপডেট করুন"""
        try:
            sequence = self.env['ir.sequence'].search([('code', '=', sequence_code)], limit=1)
            if sequence:
                # sequence.number_next_actual is integer
                if sequence.number_next_actual <= serial_num:
                    sequence.write({'number_next_actual': serial_num + 1})
                    _logger.info("Updated %s from %s to %s", sequence_code, sequence.number_next_actual - 1,
                                 serial_num + 1)
        except Exception as e:
            _logger.error("Error updating sequence %s: %s", sequence_code, str(e))


    # @api.model
    # def create(self, vals):
    #
    #     # 1️⃣ Respect Excel / CSV import
    #     if vals.get('employee_id_serial'):
    #         return super().create(vals)
    #
    #     # 2️⃣ Get company safely
    #     company = None
    #     company_id = vals.get('company_id')
    #     if company_id:
    #         company = self.env['res.company'].browse(company_id)
    #     else:
    #         company = self.env.company
    #
    #     # 3️⃣ Apply ONLY for Good Bags
    #     if company and company.name == 'Good Bags & Accessories Ltd.(Worker)':
    #
    #         emp_type_name = vals.get('emp_type_name')
    #         sequence_code = False
    #
    #         if emp_type_name == 'ems':
    #             sequence_code = 'employee.factory.ems.serial'
    #         elif emp_type_name == 'emw':
    #             sequence_code = 'employee.factory.emw.serial'
    #
    #         if sequence_code:
    #             serial = self.env['ir.sequence'].next_by_code(sequence_code)
    #             if serial:
    #                 vals['employee_id_serial'] = serial
    #
    #         return super().create(vals)
    #
    #     # 4️⃣ Other companies → default logic
    #     serial = self.env['ir.sequence'].next_by_code('employee.serial.number')
    #     if serial:
    #         company_code = company.short_code or ''
    #         vals['employee_id_serial'] = f"{company_code}{serial}" if company_code else serial
    #
    #     return super().create(vals)

    def name_get(self):
        res = []
        for rec in self:
            # Display as: [Serial] Name
            name = f"[{rec.employee_id_serial}] {rec.name}"
            res.append((rec.id, name))
        return res



    
