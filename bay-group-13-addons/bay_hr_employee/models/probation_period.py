# coding=utf-8
from odoo import fields, models, api
from odoo.addons.helper import validator


class ProbationPeriod(models.Model):
    """ To create probation period length """
    _name = 'hr.probation.period'

    length = fields.Integer(string='Value', size=10, required=True)
    unit = fields.Selection([
        ('days', 'Days'),
        ('weeks', 'Weeks'),
        ('months', 'Months')
    ], required=True, default="")

    name = fields.Char(string='name', required=True, compute='_get_concatenate_values', store=True,
                       readonly=True, default="")

    @api.onchange('length')
    def _remove_space_length(self):
        for r in self:
            if r.length:
                r.length = str(r.length).strip()

    # @api.multi
    @api.depends('length', 'unit')
    def _get_concatenate_values(self):
        for record in self:
            if record.length and record.unit:
                record.name = "%d %s" % (record.length, record.unit)

    # @api.multi
    @api.constrains('name')
    def _check_unique_constraint_name(self):
        msg = "Probation Period"
        envobj = self.env['hr.probation.period']

        conditionlist1 = [('name', '=ilike', self.name)]
        validator.check_duplicate_value(self, envobj, conditionlist1, msg)
