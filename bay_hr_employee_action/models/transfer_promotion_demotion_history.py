# coding=utf-8
from odoo import models, fields, api, exceptions, _
from datetime import timedelta


class TransferPromotionDemotionHistory(models.Model):
    """ Employee transfer or promotion/demotion history model """

    _name = 'bay.transfer.promotion.demotion.history'
    _description = 'Transfer, promotion/demotion history'
    _rec_name = 'user_id'
    _order = 'effective_date desc'

    READONLY_STATES = {
        'approved': [('readonly', True)],
        'canceled': [('readonly', True)],
    }

    user_id = fields.Many2one('res.users', string="User Name", required=True, states=READONLY_STATES)
    # odoo 13 converting
    current_loc_id = fields.Many2one('res.company', string="Current Company", required=True, states=READONLY_STATES)
    new_loc_id = fields.Many2one('res.company', string="New Company", required=True, states=READONLY_STATES)
    
    current_work_loc_id = fields.Many2one('stock.location', string="Current Location", required=True, states=READONLY_STATES)
    new_work_loc_id = fields.Many2one('stock.location', string="New Location", required=True, states=READONLY_STATES) #domain=[('usage', '!=', 'shop')]
    
    is_same_loc = fields.Boolean(default=False)
    effective_date = fields.Date(string='Effective Date', required=True, states=READONLY_STATES)
    to_date = fields.Date(string="To Date", required=False, states=READONLY_STATES)
    current_dept_id = fields.Many2one('hr.department', string='Current Department', required=True,
                                      states=READONLY_STATES)
    new_dept_id = fields.Many2one('hr.department', string="New Department", required=True, states=READONLY_STATES)
    current_designation_id = fields.Many2one('hr.job', string='Current Designation', required=True,
                                             states=READONLY_STATES)
    new_designation_id = fields.Many2one('hr.job', string='New Designation', required=True, states=READONLY_STATES)
    transfer_type = fields.Selection([
        ('promotion', 'Promotion'),
        ('demotion', 'Demotion'),
        ('re_designation', 'Re-Designation'),
        ('official_transfer', 'Official Transfer'),
    ], default="", string="Transfer Type", requierd=False, help="Is it promotion or demotion?", states=READONLY_STATES)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('approved', 'Approved'),
        ('canceled', 'Cancelled')
    ], default='draft', required=True)
    multi_company_permission = fields.Boolean(string="Multi Company Permission", default=False,
                                              help="If user need multi company permission.")

    # Current contract fields (readonly)
    current_contract_id = fields.Many2one('hr.contract', string='Current Contract', readonly=True,
                                          compute='_compute_current_contract', store=False)
    current_contract_employee = fields.Many2one('hr.employee', string='Current Employee', readonly=True, compute='_compute_current_contract',)
    current_contract_employee_department = fields.Many2one('hr.department', string='Current Department', readonly=True,
                                                compute='_compute_current_contract', )
    current_contract_employee_cost_center = fields.Many2one('res.company', string='Cost Center', readonly=True,
                                                           compute='_compute_current_contract', )
    current_contract_employee_meal_canteen = fields.Many2one('canteen.canteen', string='Canteen', readonly=True,
                                                            compute='_compute_current_contract', )
    current_contract_employee_company = fields.Many2one('res.company', string='Company', readonly=True,
                                                             compute='_compute_current_contract', )
    current_contract_employee_category = fields.Many2one('hr.contract.type', string='Employee Category', readonly=True,
                                                        compute='_compute_current_contract', )
    current_contract_salary_structure = fields.Many2one('hr.payroll.structure', string='Salary Structure', readonly=True,
                                                         compute='_compute_current_contract', )
    current_wage = fields.Float(string='Current Wage', readonly=True, compute='_compute_current_contract', store=False)
    contract_start_date = fields.Date(string='Contract Start Date', readonly=True, compute='_compute_current_contract',
                                      store=False)

    def _get_employee(self, user):
        """ Helper method to get employee from user """
        resource = self.env['resource.resource'].search([('user_id', '=', user.id)], limit=1)
        if resource:
            return self.env['hr.employee'].search([('resource_id', '=', resource.id)], limit=1)
        return False

    @api.depends('user_id')
    def _compute_current_contract(self):
        """ Compute current contract details for the employee """
        for record in self:
            if record.user_id:
                employee = self._get_employee(record.user_id)
                if employee:
                    current_contract = self.env['hr.contract'].search([
                        ('employee_id', '=', employee.id),
                        ('state', '=', 'open')
                    ], limit=1)

                    if current_contract:
                        record.current_contract_id = current_contract.id
                        record.current_wage = current_contract.wage
                        record.contract_start_date = current_contract.date_start
                        record.current_contract_employee = current_contract.employee_id
                        record.current_contract_employee_department = current_contract.department_id
                        record.current_contract_employee_cost_center = current_contract.cost_center
                        record.current_contract_employee_meal_canteen = current_contract.meal_canteen_id.id if current_contract.meal_canteen_id else False
                        record.current_contract_employee_company = current_contract.company_id
                        record.current_contract_employee_category = current_contract.type_id
                        record.current_contract_salary_structure = current_contract.struct_id.id if current_contract.struct_id else False
                    else:
                        record.current_contract_id = False
                        record.current_wage = 0.0
                        record.contract_start_date = False
                        record.contract_end_date = False
                        # Reset all fields when no contract
                        record.current_contract_employee = False
                        record.current_contract_employee_department = False
                        record.current_contract_employee_cost_center = False
                        record.current_contract_employee_meal_canteen = False
                        record.current_contract_employee_company = False
                        record.current_contract_employee_category = False
                        record.current_contract_salary_structure = False
                else:
                    record.current_contract_id = False
                    record.current_wage = 0.0
                    record.contract_start_date = False
                    record.contract_end_date = False
                    # Reset all fields when no employee
                    record.current_contract_employee = False
                    record.current_contract_employee_department = False
                    record.current_contract_employee_cost_center = False
                    record.current_contract_employee_meal_canteen = False
                    record.current_contract_employee_company = False
                    record.current_contract_employee_category = False
                    record.current_contract_salary_structure = False
            else:
                record.current_contract_id = False
                record.current_wage = 0.0
                record.contract_start_date = False
                record.contract_end_date = False
                # Reset all fields when no user
                record.current_contract_employee = False
                record.current_contract_employee_department = False
                record.current_contract_employee_cost_center = False
                record.current_contract_employee_meal_canteen = False
                record.current_contract_employee_company = False
                record.current_contract_employee_category = False
                record.current_contract_salary_structure = False

    @api.onchange('current_dept_id', 'new_dept_id', 'current_designation_id', 'new_designation_id')
    def _get_is_same_location(self):
        """ by this flag transfer_type will change it's behave
            this flag will be action if at least designations or department is changed
         """
        if self.current_dept_id and self.new_dept_id and self.current_designation_id and self.new_designation_id and \
                (
                        self.current_dept_id.id != self.new_dept_id.id or self.current_designation_id.id != self.new_designation_id.id):
            self.is_same_loc = True
        else:
            self.is_same_loc = False
            self.transfer_type = ""

    # @api.onchange('new_dept_id')
    # def _onchange_new_dept_id(self):
    #     self.new_designation_id = ''
    #     self.is_same_loc = False

    # @api.multi
    def unlink(self):
        """ Overwrite unlink method """
        for r in self:
            if r.state != 'draft':
                raise exceptions.UserError(_("Only 'Draft' record can be deleted."))
        return super(TransferPromotionDemotionHistory, self).unlink()

    # @api.multi
    @api.constrains('current_loc_id', 'new_loc_id', 'current_designation_id', 'new_designation_id', 'current_dept_id',
                    'new_dept_id')
    def _check_changes(self):
        for record in self:
            """ Check at least one change form (location, department or designation) """
            if record.current_designation_id.id == record.new_designation_id.id and \
                    record.current_dept_id.id == record.new_dept_id.id and \
                    record.current_loc_id.id == record.new_loc_id.id:
                raise exceptions.ValidationError(_("At least location or department or designation must be different"))

    # @api.multi
    @api.constrains('transfer_type')
    def _constraint_transfer_type(self):
        if self.current_designation_id.id != self.new_designation_id.id and not self.transfer_type:
            raise exceptions.ValidationError(_("Please set Transfer Type"))

    # @api.multi
    @api.constrains('effective_date')
    def _constraint_effective_date(self):
        """ Check if effective date is less than or not from previous record effective date  """
        for record in self:
            e_date = fields.Datetime.from_string(record.effective_date)
            last_record = self.search([('user_id', '=', record.user_id.id), ('state', '=', 'approved')], limit=1,
                                      order='id desc')
            last_effective_date = fields.Datetime.from_string(last_record.effective_date)
            # current_date = fields.Datetime.from_string(date.today().strftime('%Y-%m-%d'))

            if e_date and last_effective_date and e_date <= last_effective_date:
                raise exceptions.ValidationError(
                    _("Effective date can't be less than or equal to '{0}'".format(last_record.effective_date)))

    @api.onchange('user_id')
    def _onchange_user_id(self):
        """ Return user current designation and job location depending on user"""
        if self.user_id:
            resource = self.env['resource.resource'].search([('user_id', '=', self.user_id.id)], limit=1)
            employee = self.env['hr.employee'].search([('resource_id', '=', resource.id)], limit=1)
            if employee:
                self.current_designation_id = employee.job_id
                # odoo 13 convert
                # self.current_loc_id = employee.work_location_id
                self.current_loc_id = employee.company_id
                self.current_dept_id = employee.department_id
                self.current_work_loc_id = employee.work_location_id
            else:
                self.current_loc_id = ""
                self.current_designation_id = ""
                self.current_dept_id = ""
                self.current_work_loc_id = ""
        else:
            self.current_loc_id = ""
            self.current_designation_id = ""
            self.current_dept_id = ""
            self.current_work_loc_id = ""
            
    # @api.multi
    def action_cancel(self):
        """ state marked as canceled """
        self.state = 'canceled'

    # @api.multi
    def action_approve(self):
        """ State marked as approved """
        self._update_res_users()
        self._update_pims_info()
        self._update_previous_record_to_date()
        self.state = 'approved'

    def _update_res_users(self):
        """ Update default location, operating unit, default operating unit in res_users """
        # todo have to check if the user is sales man or sales manager
        # For salesman
        # user = self.env['res.users'].browse(self.user_id.id)
        # if user.has_group('bay_pos.pos_group_shop_manager'):
        #     print "Shop Manager"

        # if user.has_group('bay_pos.pos_group_shop_user'):
        #     print "Sales Man"

        if self.current_loc_id.id != self.new_loc_id.id:
            user = self.env['res.users'].search([('id', '=', self.user_id.id)], limit=1)
            # pos_config = self.env['pos.config'].search([('stock_location_id', '=', self.new_loc_id.id),
            #                                             ('active', '=', True)], limit=1)
            if self.multi_company_permission:
                user.write({
                    # odoo 13 converte

                    # 'def_loc_id': self.new_loc_id.id,
                    # 'default_operating_unit_id': pos_config.operating_unit_id.id,
                    # 'operating_unit_ids': [(6, 0, [pos_config.operating_unit_id.id])]
                    # 'company_ids': [(6, 0, [self.new_loc_id.id])],
                    'company_ids': [(4, self.new_loc_id.id)],
                    'company_id': self.new_loc_id.id
                })
            else:
                user.write({
                    # odoo 13 converte

                    # 'def_loc_id': self.new_loc_id.id,
                    # 'default_operating_unit_id': pos_config.operating_unit_id.id,
                    # 'operating_unit_ids': [(6, 0, [pos_config.operating_unit_id.id])]
                    'company_ids': [(6, 0, [self.new_loc_id.id])],
                    # 'company_ids': [(4,self.new_loc_id.id)],
                    'company_id': self.new_loc_id.id
                })

    def _update_previous_record_to_date(self):
        """ Update previous record to_date of this employee  """
        last_record = self.search([('user_id', '=', self.user_id.id), ('state', '=', 'approved')], limit=1,
                                  order='id desc')
        if last_record:
            to_date = fields.Datetime.from_string(self.effective_date) + timedelta(days=-1)
            last_record.write({
                'to_date': to_date
            })

    def _update_pims_info(self):
        """ Update employee information if job_location or department or designation changed"""
        resource = self.env['resource.resource'].search([('user_id', '=', self.user_id.id)], limit=1)
        employee = self.env['hr.employee'].search([('resource_id', '=', resource.id)], limit=1)

        # create new transfer history of related employee
        if employee.work_location_id.id != self.new_loc_id.id:
            transfer = self.env['bay.hr.employee.transfer.history']
            transfer.create({
                'employee_id': employee.id,
                'from_location': self.current_loc_id.name,
                'to_location': self.new_loc_id.name,
                'effective_date': self.effective_date
            })

            # update job_location in pims form
            employee.write({
                #'work_location_id': False,  # self.new_loc_id.id,

                # odoo 13 convert
                'company_id': self.new_loc_id.id,
                # 'concern_unit': self.new_loc_id.id,
                'work_location_id':self.new_work_loc_id.id,
                'address_id': self.new_loc_id.partner_id.id or False,
                'parent_id': None,
                'reporting_body': None,
                "coach_id": None,
                #"leave_manager_id": None,
                "job_title": self.new_designation_id.name
            })
            
        # create Promotion/Demotion/Re-Designation History
        if (employee.job_id.id != self.new_designation_id.id) or (employee.department_id.id != self.new_dept_id.id):
            promotion_demotion = self.env['bay.hr.employee.promotion.demotion.history']
            promotion_demotion.create({
                'employee_id': employee.id,
                'type': self.transfer_type,
                'to_designation': self.new_designation_id.id,
                'effective_date': self.effective_date
            })

            # If designation change then update job_id in pims form
            if employee.job_id.id != self.new_designation_id.id:
                employee.write({
                    'job_id': self.new_designation_id.id
                })

            # If department change then update job_id in pims form
            if employee.department_id.id != self.new_designation_id.id:
                employee.write({
                    'department_id': self.new_dept_id.id,
                })
