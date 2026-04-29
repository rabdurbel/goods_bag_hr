from odoo import api, fields, models
from odoo.addons.helper import validator


class HrEmployeeType(models.Model):
    _name = 'hr.employee.type'
    
    name = fields.Char(string="Employee Type",size=100,required=1)

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    # @api.multi
    @api.constrains('name')
    def _check_unique_constraint_name(self):
        msg = 'Employee Type "%s"' % self.name
        envobj = self.env['hr.employee.type']
        conditionlist = [('name', '=', self.name)]
        validator.check_duplicate_value(self, envobj, conditionlist, msg)
