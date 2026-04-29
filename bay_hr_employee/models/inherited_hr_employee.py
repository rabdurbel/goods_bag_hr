from odoo import api, fields, models, exceptions, _
from odoo.addons.helper import validator
import re
from dateutil.relativedelta import relativedelta
import datetime
from datetime import timedelta


class InheritedHrEmployee(models.Model):
    """ Add some fields in hr.employee model as per BEL requirements"""
    _inherit = 'hr.employee'

    @api.model
    def _get_default_country(self):
        id = ''
        contry_obj = self.env['res.country'].search([('code', '=ilike', 'bd')], limit=1)
        if contry_obj:
            id = contry_obj[0].id
        return id

    company_id = fields.Many2one('res.company', string="Company", tracking=True,)
    employee_id_serial = fields.Char(string="EMP ID", copy=False, randomly=True, index=True)
    image_two = fields.Binary(string="Image2")
    image_three = fields.Binary(string="Image3")
    image_two_main = fields.Boolean(string="Set Image2 as Main")
    image_three_main = fields.Boolean(string="Set Image3 as Main")
    work_location_company = fields.Many2one('res.company', string="Work Company")
    bank_routing_number = fields.Char(string="Bank Routing")
    # ID
    identification_id = fields.Char(string='Master ID', groups="hr.group_hr_user", tracking=True,
                                    help="Based on YYYY-MM-DD HH:MM")  # required=True, , unique=False; It replaced from main table
    id_card_no = fields.Char(string="ID Card No (Old)", size=20, groups="hr.group_hr_user")
    door_card_no = fields.Char(string="Door Card No", size=20, groups="hr.group_hr_user")

    # for job grade
    job_grade = fields.Many2one("hr.job.grade", string="Job Grade", ondelete='restrict', groups="hr.group_hr_user")
    grade_type = fields.Many2one("hr.job.grade.type", string="Grade Type", ondelete='restrict',
                                 groups="hr.group_hr_user")
    job_level = fields.Many2one("hr.job.level", string="Job Level", ondelete='restrict', groups="hr.group_hr_user")

    # for family
    fam_father = fields.Char(string="Father's Name", size=100, groups="hr.group_hr_user")
    fam_father_occupation = fields.Char("Father's Occupation", size=100, groups="hr.group_hr_user")
    fam_mother = fields.Char("Mother's Name", size=100, groups="hr.group_hr_user")
    fam_mother_occupation = fields.Char("Mother's Occupation", size=100, groups="hr.group_hr_user")
    fam_spouse = fields.Char(string="Spouse's Name", size=100, groups="hr.group_hr_user")
    fam_spouse_occupation = fields.Char(string="Spouse's Occupation", size=100, groups="hr.group_hr_user")
    fam_spouse_qualification = fields.Char(string="Spouse's Qualification", size=100, groups="hr.group_hr_user")
    fam_spouse_organization = fields.Char(string="Spouse's Organization", size=100, groups="hr.group_hr_user")
    fam_spouse_designation = fields.Char(string="Spouse's Designation", size=100, groups="hr.group_hr_user")

    no_of_male_children = fields.Integer(string="No. of Male Children", groups="hr.group_hr_user")
    no_of_female_children = fields.Integer(string="No. of Female Children", groups="hr.group_hr_user")

    # category_ids = fields.Many2one('hr.employee.category', string='Employee Type')
    employee_type = fields.Many2one('hr.employee.type', ondelete='restrict', string='Employee Type')
    passport_id = fields.Char(string='Passport No', size=20, groups='hr.group_hr_user')
    reporting_body = fields.Many2one('hr.job', string="Reporting Designation", related='parent_id.job_id',
                                     groups="hr.group_hr_user")
    parent_dept_id = fields.Many2one('hr.department', string="Parent Department", related='department_id.parent_id',
                                     groups="hr.group_hr_user")
    dependent_ids = fields.One2many('hr.employee.dependent', 'employee_id', help='Dependents')
    sibling_ids = fields.One2many('hr.employee.siblings', 'employee_id',
                                  'Name, Age, Occupation & Contact Details of Siblings',
                                  help='Name, Age, Occupation & Contact Details of Siblings')
    extra_curri_ids = fields.One2many('hr.employee.activities', 'employee_id',
                                      string="Extra Curricular Activities & Interests")

    medical_info = fields.Text(string='Medical Information', size=200, groups="hr.group_hr_user")

    housing_status = fields.Selection(
        string='Housing Status',
        selection=[('own', 'Own Home'), ('rent', 'Rent'), ('dorm', 'Dormitory'), ('other', 'Others')],
        help='Type of accommodation', default='', groups="hr.group_hr_user")

    is_previous_applicant = fields.Boolean('Previous Applied?',
                                           help="Have you previously applied for any employment in This Company?",
                                           default=False, groups="hr.group_hr_user")
    previous_applied_post = fields.Char(string="Previously Applied Position", size=100, groups="hr.group_hr_user")
    previous_applied_year = fields.Char(string="Year", groups="hr.group_hr_user")

    known_people_bay_grp_ids = fields.One2many('hr.employee.relatives.bay.grp', 'employee_id',
                                               string="Relatives, friends or known people working in BAY Group",
                                               help="Relatives include spouse, son, daughter, step son, step daughter, full brother and sister, first line of in-laws, uncle, aunty, nephew, niece and direct grand children.")

    known_people_outside_bay_grp_ids = fields.One2many('hr.employee.relatives.outside.bay.grp', 'employee_id',
                                                       string="Relatives, friends or known people working in other than BAY Group",
                                                       help="Relatives include spouse, son, daughter, step son, step daughter, full brother and sister, first line of in-laws, uncle, aunty, nephew, niece and direct grand children.")

    application_date = fields.Date(string="Date", groups="hr.group_hr_user")

    fax_no = fields.Char(string="Fax No(Official)", size=100, groups="hr.group_hr_user")
    # concern_unit = fields.Many2one('res.company', string='Concern Unit')
    company_unit_id = fields.Many2one('company.unit', String="Company Unit", ondelete='restrict',
                                      groups="hr.group_hr_user")
    work_location_id = fields.Many2one('stock.location', String="Job Location", ondelete='restrict',
                                       groups="hr.group_hr_user")
    # shift = fields.Many2one('resource.calendar', string="Shift")

    religion = fields.Selection([('islam', 'Islam'), ('sanatan', ' Sanatan'),
                                 ('buddhism', 'Buddhism'), ('christianity', 'Christianity'), ('others', 'Others')],
                                string="Religion", default='', groups="hr.group_hr_user")
    blood_group = fields.Selection(
        [('o_neg', 'O-'), ('o_pos', 'O+'), ('b_neg', 'B-'), ('b_pos', 'B+'), ('a_neg', 'A-'), ('a_pos', 'A+',),
         ('ab_neg', 'AB-'), ('ab_pos', 'AB+')], string="Blood Group", default='', groups="hr.group_hr_user")
    height = fields.Char(string="Height (in Feet & Inches)", size=15, groups="hr.group_hr_user")
    weight = fields.Integer(string="Weight (in Kilograms)", groups="hr.group_hr_user")
    tax_id = fields.Char(string="TIN", size=100, groups="hr.group_hr_user")

    present_address = fields.Text(string='Present Address', size=200, groups="hr.group_hr_user")
    p_address_id = fields.Text(string='Permanent Address', size=200, groups="hr.group_hr_user")
    # address_home_id = fields.Text(string='Present Address', size=200)
    # address_home_id = fields.Many2one('res.partner', string='Home Address')
    country_id = fields.Many2one('res.country', string='Nationality (Country)', default=_get_default_country,
                                 ondelete='restrict', groups="hr.group_hr_user")
    email_personal = fields.Char(string='Email(Personal)', size=100, groups="hr.group_hr_user")
    contact_no = fields.Char(string="Contact Number", size=100, groups="hr.group_hr_user")
    e_contact_no = fields.Char(string="Emergency Contact", size=100, groups="hr.group_hr_user")  # not used
    r_e_contact_no = fields.Char(string="Relation", size=100, groups="hr.group_hr_user")  # not used
    nid = fields.Char(string="NID", size=25, groups="hr.group_hr_user")

    job_id = fields.Many2one('hr.job', 'Designation',
                             domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
                             groups="hr.group_hr_user")
    parent_id = fields.Many2one('hr.employee', 'Reporting Manager')
    coach_id = fields.Many2one('hr.employee', 'Supervisor',
                               groups="hr.group_hr_user")  # domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",

    #     p_bank_account_no = fields.Many2one('res.partner.bank', string='Bank A/C(Personal)',
    #                                         help='Employee Personal Account', groups='hr.group_hr_user')
    #     p_bank_name = fields.Char(string="Bank Name(Personal)", size=100, help="Bank Name of personal A/C")
    #     p_name_of_nominee = fields.Char(string="NomineeName(Personal)", size=100, help="Nominee of Personal A/C")
    #     bank_account_id = fields.Many2one('res.partner.bank', string='Bank A/C(Salary)',
    #                                       help='Employee salary account', groups='hr.group_hr_user')

    p_bank_name = fields.Many2one('hr.bank', string="Bank Name", help="Personal A/C Bank Name", ondelete='restrict',
                                  groups="hr.group_hr_user")
    p_bank_account_no = fields.Char(string='Account No',
                                    help='Personal Account No', groups="hr.group_hr_user")
    p_account_type = fields.Selection([('normal', 'Normal'), ('salary', 'Salary')],
                                      string="Account Type", default='', help="Personal A/C Type",
                                      groups="hr.group_hr_user")
    p_account_holder = fields.Char(string="Account Holder", size=100, help="Personal A/C Account Holder",
                                   groups="hr.group_hr_user")
    p_name_of_nominee = fields.Char(string="Nominee Name", size=100, help="Personal A/C Nominee Name",
                                    groups="hr.group_hr_user")
    # p_relation_with_nominee = fields.Char(string="Relation(Nominee)", size=100, help="Personal A/C Relation with Nominee")
    p_relation_with_nominee = fields.Many2one('hr.employee.contact.relation', string="Relation(Nominee)", size=100,
                                              help="Personal A/C Relation with Nominee", ondelete='restrict',
                                              groups="hr.group_hr_user")

    #     bank_account_id = fields.Many2one('res.partner.bank', string='Bank A/C(Salary)',
    #                                       help='Employee salary account', groups='hr.group_hr_user')

    s_bank_name = fields.Many2one('hr.bank', string="Bank Name", size=100, help="Salary A/C Bank Name",
                                  ondelete='restrict', groups="hr.group_hr_user")
    s_bank_account_no = fields.Char(string='Bank A/C',
                                    help='Salary Account No', groups="hr.group_hr_user")
    s_account_type = fields.Selection([('normal', 'Normal'), ('salary', 'Salary')],
                                      string="Account Type", default='', help="Salary A/C Type",
                                      groups="hr.group_hr_user")
    s_account_holder = fields.Char(string="Account Holder", size=100, help="Salary A/C Account Holder",
                                   groups="hr.group_hr_user")
    s_name_of_nominee = fields.Char(string='Nominee Name', size=100, help="Salary A/C Nominee Name",
                                    groups="hr.group_hr_user")
    # s_relation_with_nominee = fields.Char(string="Relation(Nominee)", size=100, help="Salary A/C Relation with Nominee")
    s_relation_with_nominee = fields.Many2one('hr.employee.contact.relation', string="Relation(Nominee)", size=100,
                                              help="Salary A/C Relation with Nominee", groups="hr.group_hr_user")

    s_occupation_of_nominee = fields.Char(string="Nominee Occupation", size=100, help="Personal A/C Nominee Occupation",
                                          groups="hr.group_hr_user")
    s_contact_email_of_nominee = fields.Char(string="Nominee Contact No. & Email", size=200,
                                             help="Personal A/C Nominee Contact No. & Email",
                                             groups="hr.group_hr_user")
    s_office_address_of_nominee = fields.Char(string="Nominee office Address", size=100,
                                              help="Personal A/C Nominee Address",
                                              groups="hr.group_hr_user")
    s_nominee_image = fields.Binary(string="Nominee Image", help="Select your Nominee image", groups="hr.group_hr_user")
    # date_of_joining = fields.Date("Date of Joining")
    probation_period = fields.Many2one('hr.probation.period', string="Probation Period", ondelete='restrict',
                                       groups="hr.group_hr_user")
    date_of_confirmation = fields.Date("Date of Confirmation", groups="hr.group_hr_user")
    start_date_of_contract = fields.Date("Contract Start Date", groups="hr.group_hr_user")
    end_date_of_contract = fields.Date("Contract End Date", groups="hr.group_hr_user")
    job_description = fields.Text(string='Job Descriptions', help="Summery of job responsibility", size=300,
                                  groups="hr.group_hr_user")

    signature = fields.Binary(string="Signature", help="Select your signature image", groups="hr.group_hr_user")

    reference = fields.Text(string="Reference", size=250, groups="hr.group_hr_user")

    age = fields.Char(
        string='Age',
        readonly=True,
        compute='_compute_age'
        , groups="hr.group_hr_user")

    initial_employment_date = fields.Date(
        string='Date of Joining',
        help='Date of first employment if it was before the start of the '
             'first contract in the system.', groups="hr.group_hr_user")

    length_of_service = fields.Char(
        string='Length of Service',
        compute='_compute_service_length', groups="hr.group_hr_user")

    em_contact_ids = fields.One2many('hr.emergency.contacts', 'employee_id', string="Emergency Contacts",
                                     groups="hr.group_hr_user")
    home_town_id = fields.Many2one('district', string="District", ondelete='restrict', help="Home Town",
                                   groups="hr.group_hr_user")
    home_division_id = fields.Many2one('division', string="Division", ondelete='restrict', groups="hr.group_hr_user")
    # home_town = fields.Char('Home Town', size=100)
    driving_license = fields.Char(string='Driving License', size=100, groups="hr.group_hr_user")
    document_line_ids = fields.One2many('hr.employee.document.line', 'master_id', string='Document Line Ids',
                                        groups="hr.group_hr_user")
    letter_ids = fields.One2many('hr.employee.letters.history', 'employee_id', string="Letters",
                                 groups="hr.group_hr_user")
    ##comment open
    # @api.model
    # def create(self, vals):
    #     company_id = vals.get('company_id')
    #     company = self.env['res.company'].browse(company_id)
    #     print("company", company)
    #     company_code = company.short_code if company.short_code else ''
    #     print('company_code', company_code)
    #     serial_number = self.env['ir.sequence'].next_by_code('employee.serial.number')
    #     print('serial_number', serial_number)
    #     if serial_number:
    #         if company_code:
    #             serial_number = f"{company_code}{serial_number}"
    #         vals['employee_id_serial'] = serial_number
    #     result = super(InheritedHrEmployee, self).create(vals)
    #     return result

    @api.onchange('image_two_main', 'image_three_main')
    def _onchange_image_selection(self):
        # Reset image_1920 if neither image_two_main nor image_three_main is selected
        if not self.image_two_main and not self.image_three_main:
            self.image_1920 = self.image_1920
        # If image_two_main is selected
        elif self.image_two_main:
            self.image_1920 = self.image_two
            # Ensure image_three_main is set to False
            self.image_three_main = False
        # If image_three_main is selected
        elif self.image_three_main:
            self.image_1920 = self.image_three
            # Ensure image_two_main is set to False
            self.image_two_main = False

    def write(self, vals):
        result = super(InheritedHrEmployee, self).write(vals)
        if vals.get('image_two_main') or vals.get('image_three_main'):
            # Reload the record to ensure that we have the latest values
            self.ensure_one()
            self._onchange_image_selection()
        return result

    def name_get(self):
        show_designation_flag = self._context.get('show_designation', False)
        if show_designation_flag == False:
            return super(InheritedHrEmployee, self).name_get()
        else:
            result = []
            for record in self:
                name = record.name
                if show_designation_flag:
                    if record.job_id:
                        name = "%s [%s]" % (name, record.job_id.name_get()[0][1])
                        # name = "%s [%s]" % (name, record.job_id.name)
                result.append((record.id, name))
            return result
            # <field name="coach_id" context="{'show_designation': 1}" options='{"always_reload": True}'/>

    # @api.multi
    @api.depends('birthday')
    def _compute_age(self):
        for record in self:
            if record.birthday:
                t_age = relativedelta(
                    fields.Date.from_string(fields.Date.today()),
                    fields.Date.from_string(record.birthday))
                record.age = "{y} years, {m} months, {d} days".format(y=t_age.years, m=t_age.months, d=t_age.days)
            else:
                record.age = 0

    @api.depends('initial_employment_date')
    def _compute_service_length(self):
        for record in self:
            if record.initial_employment_date:
                date_diff = relativedelta(
                    fields.Date.from_string(fields.Date.today()),
                    fields.Date.from_string(record.initial_employment_date))
                record.length_of_service = "{y} years, {m} months, {d} days".format(y=date_diff.years,
                                                                                    m=date_diff.months, d=date_diff.days
                                                                                    )
            else:
                record.length_of_service = 0

    @api.onchange('job_grade')
    def _onchange_job_grade(self):
        """ Set Grade Type and Job Level onchange of job grade """
        for record in self:
            if record.job_grade:
                record.grade_type = record.job_grade.grade_type
                record.job_level = record.job_grade.job_level
            else:
                record.grade_type = ""
                record.job_level = ""

    @api.onchange('passport_id')
    def _remove_space_passport_id(self):
        for r in self:
            if r.passport_id:
                r.passport_id = str(r.passport_id).strip()

    # @api.multi
    @api.constrains('passport_id')
    def _check_unique_constraint_passport_id(self):
        msg = "Passport ID"
        envObj = self.env['hr.employee']

        conditionList1 = [('passport_id', '=ilike', self.passport_id)]
        validator.check_duplicate_value(self, envObj, conditionList1, msg)

    #     @api.onchange('master_id')
    #     def _remove_space_master_id(self):
    #         for r in self:
    #             if r.master_id:
    #                 r.master_id = str(r.master_id).strip()

    @api.onchange('company_id')
    def _onchange_company_id(self):
        """ Set parent_dept id onchange of department_id """
        if self.company_id:
            self.department_id = ""

    @api.onchange('department_id')
    def _onchange_department(self):
        """ Set parent_dept id onchange of department_id """
        if self.department_id:
            self.job_id = ""

    @api.onchange('job_id')
    def _onchange_job_id(self):
        """ Set job_grade on change of job_id """
        if self.job_id:
            self.job_title = self.job_id.name
            grade_line_object = self.env['hr.job.grade.line'].search([('name', '=', self.job_id.id)], limit=1)
            self.job_grade = grade_line_object.job_grade

    @api.onchange('work_location_id')
    def _onchange_location_id(self):
        # self.mobile_phone = self.work_location_id.mobile
        # self.work_phone = self.work_location_id.phone
        # self.work_email = self.work_location_id.email
        # self.work_location = self.work_location_id.name
        pass

    @api.onchange('address_id')
    def _onchange_address(self):
        # self.work_phone = self.address_id.phone
        # self.mobile_phone = self.address_id.mobile
        pass

    #     @api.onchange('identification_id')
    #     def _remove_space_identification_id(self):
    #         for field in self:
    #             if field.identification_id:
    #                 field.identification_id = str(field.identification_id).strip()

    @api.constrains('identification_id')
    def _check_unique_constraint_identification_id(self):
        msg = "Identification ID"
        envObj = self.env['hr.employee']

        conditionList1 = [('identification_id', '=ilike', self.identification_id), '|', ('active', '=', True),
                          ('active', '=', False)]
        validator.check_duplicate_value(self, envObj, conditionList1, msg)

    @api.onchange('id_card_no')
    def _remove_space_id_card_no(self):
        for r in self:
            if r.id_card_no:
                r.id_card_no = str(r.id_card_no).strip()

    @api.onchange('door_card_no')
    def _remove_space_door_card_no(self):
        for r in self:
            if r.door_card_no:
                r.door_card_no = str(r.door_card_no).strip()

    @api.onchange('nid')
    def _remove_space_nid(self):
        for r in self:
            if r.nid:
                r.nid = str(r.nid).strip()

    def _sync_user(self, user):
        vals = dict(
            # image_1920=user.image_1920,
            # work_email=user.email,
            user_id=user.id,
        )
        if user.tz:
            vals['tz'] = user.tz
        return vals

    # @api.multi
    @api.constrains('nid')
    def _check_unique_constraint_nid(self):
        for r in self:
            if r.nid and not str(r.nid).isdigit():
                raise exceptions.ValidationError(_("Please Enter number only"))
        msg = "NID"
        envObj = self.env['hr.employee']

        conditionList1 = [('nid', '=ilike', self.nid)]
        validator.check_duplicate_value(self, envObj, conditionList1, msg)

    # @api.multi
    @api.constrains('p_bank_account_no')
    def _check_unique_constraint(self):
        # raise exceptions.UserError(_(self.p_bank_account_no))
        msg = "Bank Account"
        envObj = self.env['hr.employee']

        conditionList1 = [('p_bank_account_no', '=', self.p_bank_account_no), ('p_bank_account_no', '!=', ''),
                          ('id', '!=', self.id)]
        validator.check_duplicate_value(self, envObj, conditionList1, msg)

    # @api.one
    @api.constrains('email_personal')
    def _check_email_validation(self):
        if self.email_personal:
            msg = "Personal "
            validator._validate_email(self, self.email_personal, msg)

    # @api.one
    @api.constrains('work_email')
    def _check_work_email_validation(self):
        if self.work_email:
            msg = "Official "
            validator._validate_email(self, self.work_email, msg)

    # @api.one
    @api.constrains('e_contact_no')
    def _check_e_contact_no(self):
        if self.e_contact_no:
            msg = "Emergency Contact No "
            validator._valid_phone_number(self, self.e_contact_no, msg)

    # @api.one
    @api.constrains('mobile_phone')
    def _check_mobile_phone(self):
        if self.mobile_phone:
            msg = "Cell No(Official) "
            validator._valid_phone_number(self, self.mobile_phone, msg)

    @api.constrains('start_date_of_contract', 'end_date_of_contract')
    def _check_date(self):
        """ Check if start_date_of_contract is greater than end_date_of_contract """
        f_date = fields.Datetime.from_string(self.start_date_of_contract)
        t_date = fields.Datetime.from_string(self.end_date_of_contract)
        if self.start_date_of_contract and self.end_date_of_contract and t_date <= f_date:
            raise exceptions.UserError(
                _("Start date of contract can't be greater than or equal to End date of contract Date"))

    @api.constrains('initial_employment_date', 'date_of_confirmation')
    def _check_employment_date(self):
        """ Check if initial_employment_date is greater than date_of_confirmation """
        f_date = fields.Datetime.from_string(self.initial_employment_date)
        t_date = fields.Datetime.from_string(self.date_of_confirmation)
        if self.initial_employment_date and self.date_of_confirmation and t_date < f_date:
            raise exceptions.UserError(
                _("Date of Joining can't be greater than Date of Confirmation"))

    @api.constrains('initial_employment_date', 'birthday')
    def _check_birthday(self):
        """ Check if birthday is greater than initial_employment_date """
        f_date = fields.Datetime.from_string(self.birthday)
        t_date = fields.Datetime.from_string(self.initial_employment_date)
        if self.initial_employment_date and self.birthday and t_date < f_date:
            raise exceptions.UserError(
                _("Birth Date can't be greater than Joining Date"))

    def generate_random_barcode(self):
        for employee in self:
            # employee.barcode = '041'+"".join(choice(digits) for i in range(9))

            emp_joining_dtime = self.initial_employment_date
            if not emp_joining_dtime:
                raise exceptions.UserError(_("Date of Joining required!"))
            else:
                emp_id = ''
                try:
                    year = str(emp_joining_dtime.year)
                    month = str(emp_joining_dtime.month).zfill(2)
                    day = str(emp_joining_dtime.day).zfill(2)
                    hour = str((datetime.now() + timedelta(hours=6)).hour).zfill(2)
                    minute = str(datetime.now().minute).zfill(2)
                    # second = str(datetime.now().second).zfill(2)

                    emp_id = str(year) + str(month) + str(day) + str(hour) + str(minute)
                    if len(emp_id) != 12:
                        raise exceptions.UserError(_("Failed to generate 12 digits ID!"))
                    else:
                        sql = '''SELECT barcode FROM hr_employee where barcode = '%s' limit 1;''' % (emp_id)
                        self.env.cr.execute(sql)
                        result = self.env.cr.dictfetchall()
                        if result:
                            min_add_time = datetime.now() + timedelta(minutes=1)
                            hour = str(min_add_time.hour).zfill(2)
                            minute = str(min_add_time.minute).zfill(2)
                            emp_id = str(year) + str(month) + str(day) + str(hour) + str(minute)
                            if len(emp_id) != 12:
                                raise exceptions.UserError(_("Failed to generate 12 digits ID!"))
                            else:
                                sql = '''SELECT barcode FROM hr_employee where barcode = '%s' limit 1;''' % (emp_id)
                                self.env.cr.execute(sql)
                                result = self.env.cr.dictfetchall()
                                if result:
                                    raise exceptions.UserError(_("Try again!"))

                except:
                    raise exceptions.UserError(_("Failed to generate ID!"))

                employee.identification_id = emp_id
                employee.barcode = emp_id

            # employee.barcode = '041'+"".join(choice(digits) for i in range(9))


#     @api.onchange('p_bank_account_no', 'bank_account_id')
#     def get_bank_name(self):
#         """ Get bank name onchange of s_bank_account_no from res.partner.bank """
#         if self.p_bank_account_no.bank_id:
#             # get personal bank name from bank account
#             self.p_bank_name = self.p_bank_account_no.bank_id.name
#         else:
#             self.p_bank_name = ""
# 
#         if self.bank_account_id.bank_id:
#             # get salary bank name from bank account
#             self.s_bank_name = self.bank_account_id.bank_id.name
#         else:
#             self.s_bank_name = ""


class HREmergencyContacts(models.Model):
    """ Employee Emergency Contacts """
    _name = 'hr.emergency.contacts'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    contact_no = fields.Char(string="Contact No", size=20)
    # contact_rel = fields.Char(string="Relation", size=100)
    contact_rel = fields.Many2one('hr.employee.contact.relation', string="Relation", ondelete='restrict')
    contact_name = fields.Char(string="Name", size=100)
    contact_address = fields.Text(string='Address', size=150)


class HrEmployeeDependent(models.Model):
    _name = 'hr.employee.dependent'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, ondelete="cascade")

    dependent_name = fields.Char(string="Dependent Name", size=100)
    dependent_age = fields.Integer(string="Dependent Age")
    dependent_rel = fields.Char(string="Dependent Relationship", size=100)


class HrEmployeeSiblings(models.Model):
    _name = 'hr.employee.siblings'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, ondelete="cascade")

    sibling_name = fields.Char(string="Name", size=100)
    sibling_age = fields.Integer(string="Age", size=100)
    sibling_occupation = fields.Char(string="Occupation", size=100)
    sibling_organization = fields.Char(string="Organization", size=100)
    sibling_contact = fields.Char(string="Contact", size=100)


class HrEmployeeActivities(models.Model):
    _name = 'hr.employee.activities'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, ondelete="cascade")

    activity_name = fields.Char(string="Nature of Activity", size=200, help="Name & Nature of Activity")
    award = fields.Char(string="Honors / Awards / Prize (if any)", size=100)


class HrEmployeeRelativesBayGroup(models.Model):
    _name = 'hr.employee.relatives.bay.grp'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, ondelete="cascade")

    name = fields.Char(string="Name", size=100)
    designation = fields.Char(string="Designation", size=50)
    department = fields.Char(string="Department & Workstation", size=50)
    organization = fields.Char(string="Organization", size=100)
    relation = fields.Char(string="Relationship", size=50)


class HrEmployeeRelativesOutsideBayGroup(models.Model):
    _name = 'hr.employee.relatives.outside.bay.grp'

    employee_id = fields.Many2one('hr.employee', string='Applicant', required=True)

    name = fields.Char(string="Name", size=100)
    designation_department = fields.Char(string="Designation & Department", size=150)
    organization = fields.Char(string="Organization", size=100)
    org_contact = fields.Text(string="Contact address & Phone number", size=100)
    relation = fields.Char(string="Relationship", size=50)


class HrEmployeeLettersHistory(models.Model):
    """ Employee Emergency Contacts """
    _name = 'hr.employee.letters.history'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    letter_name = fields.Char(string="Letter Name", size=20)
    # contact_rel = fields.Char(string="Relation", size=100)
    letters = fields.Many2one('hr.employee.letters', string="Letters Reference")
