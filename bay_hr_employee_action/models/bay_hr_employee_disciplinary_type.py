# coding=utf-8
from odoo import fields, models, api
from odoo.addons.helper import validator


class BayHrEmployeeDisciplinaryType(models.Model):
    """ Employee disciplinary Record Type"""

    _name = 'bay.hr.employee.disciplinary.type'

    name = fields.Char(string="Name", required=True)

    @api.onchange("name")
    def _onchange_name(self):
        """ Remove space from name """
        if self.name:
            self.name = str(self.name).strip()

    # @api.multi
    @api.constrains('name')
    def _check_unique_constraint(self):
        """ Check unique name """
        msg = "Name " + self.name
        envobj = self.env['bay.hr.employee.disciplinary.type']
        conditionlist = [('name', '=ilike', self.name)]

        validator.check_duplicate_value(self, envobj, conditionlist, msg)
