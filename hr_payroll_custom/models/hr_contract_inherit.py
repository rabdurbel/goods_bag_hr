from email.policy import default
from odoo.exceptions import UserError
from odoo import api, fields, models, _


class HrContractInherit(models.Model):
    _inherit = 'hr.contract'
    _description = 'Employee Contract inherit'

    tds_amount = fields.Integer(string="TDS", tracking=True,)
    meal_amount = fields.Float(string="Meal Cost", tracking=True,)
    friday = fields.Boolean( string="Friday", tracking=True,)
    saturday = fields.Boolean(string="Saturday", tracking=True,)
    sunday = fields.Boolean(string="Sunday", tracking=True,)
    monday = fields.Boolean(string="Monday", tracking=True,)
    tuesday = fields.Boolean(string="Tuesday", tracking=True,)
    wednesday = fields.Boolean(string="Wednesday", tracking=True,)
    thursday = fields.Boolean(string="Thursday", tracking=True,)
    arrear = fields.Float(string="Inc. Arrear", tracking=True,)
    arrear_ot = fields.Float(string="Arrear/OT", store=True, readonly=False, tracking=True)
    allowance = fields.Float(string="Allowance", tracking=True,)
    advance = fields.Float(string="Advance Due", tracking=True,)
    cost_center = fields.Many2one('res.company', string="Cost Center", tracking=True,)
    wage = fields.Monetary('Gross', required=True, tracking=True, help="Employee's monthly gross wage.")
    salary_option = fields.Selection([('bank', 'Bank'), ('cash', 'Cash')], string="Payroll Option", default='bank', tracking=True,)
    salary_split = fields.Boolean(string="Salary Split", default=False, tracking=True,)
    cost_center_split_ids = fields.One2many('multiple.cost.center', 'cost_center_split_id', string="cost_center_split_ids")
    meal_canteen_id = fields.Many2one('canteen.canteen', string="Meal Canteen")
    stamp_deduct = fields.Float(string="Stamp Deduct",tracking=True,)

    # @api.model
    # def check_state_permission(self, new_state):
    #     """Check if the current user can set state to 'open'."""
    #     restricted_states = ['open', 'close', 'cancel']
    #     # Check if company has salary_type that bypasses restriction
    #     if self.company_id and self.company_id.salary_type:
    #         return  # No restriction if company salary_type is True
    #     if new_state in restricted_states and not self.env.user.has_group('approval_module.bod_management_access_user'):
    #         raise UserError(_('You do not have permission to set the contract to %s.') % new_state)
    #
    # def write(self, vals):
    #     if 'state' in vals:
    #         self.check_state_permission(vals['state'])
    #     return super(HrContractInherit, self).write(vals)

class CostCenterSplits(models.Model):
    _name = 'multiple.cost.center'
    _description = "One employee can be multiple cost center"

    company = fields.Many2one('res.company', string="Company")
    allowance = fields.Float(string="Allowance")
    increment_arrear = fields.Float(string="Inc. Arrear")
    meal_cost = fields.Float(string="Meal Cost")
    tds_amount = fields.Float(string="TDS")
    salary = fields.Integer(string="Salary")
    cost_center_split_id = fields.Many2one('hr.contract', string="cost_center_split_id")





