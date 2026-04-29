from odoo import models, fields, api


class DepartmentInherit(models.Model):
    _inherit = 'hr.department'
    _description = "department data"

    department_priority = fields.Integer(string="Department Priority", default=None, required=True,
                                         help="Department Priority for show department in report priority base")


class DesignationInherit(models.Model):
    _inherit = 'hr.job'
    _description = "inherit hr.job for add new field"

    designation_priority = fields.Integer(string="Designation Priority", default=None, required=True,
                                          help="Designation Priority for show designation in report priority base")
