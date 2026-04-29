# coding=utf-8
from odoo import fields, models, api
from odoo.addons.helper import validator


class InheritedHRDesignation(models.Model):
    _inherit = 'hr.job'
    
    # @api.multi
    def name_get(self):
        result = []
        for record in self:
            name = record.name
            if record.department_id:
                #name = "%s [%s]" % (name, record.department_id.name_get()[0][1])
                #name = "%s (%s)" % (name, record.department_id.display_name)
                name = "%s (%s) - %s" % (name, record.department_id.name,record.department_id.company_id.short_code)
            result.append((record.id, name))
        return result
        