# coding=utf-8
from odoo import models, fields, api
from odoo.addons.helper import validator


class Particulars(models.Model):
    """ Particulars Name """

    _name = 'bay.hr.particulars'

    name = fields.Char(string="Name", required=True, help="Particular Name")
    active = fields.Boolean(string="Active", default=True)
    employee_id = fields.Many2many('hr.employee')

    @api.onchange("name")
    def _onchange_name(self):
        """ Remove space from name """
        if self.name:
            self.name = str(self.name).strip()

    #@api.multi
    @api.constrains('name')
    def _check_unique_constraint(self):
        """ Check unique name """
        msg = "Name " + self.name
        envObj = self.env['bay.hr.particulars']
        conditionList = [('name', '=ilike', self.name), '|', ('active', '=', True), ('active', '=', False)]

        validator.check_duplicate_value(self, envObj, conditionList, msg)
