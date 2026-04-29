# coding=utf-8
from odoo import fields, models


class InheritedHREmployee(models.Model):
    """ Inherited HR Employee to add transfer, promotion/demotion or disciplinary action history """

    _inherit = 'hr.employee'

    transfer_ids = fields.One2many('bay.hr.employee.transfer.history', 'employee_id', string="Transfer History")
    promotion_demotion_ids = fields.One2many('bay.hr.employee.promotion.demotion.history', 'employee_id',
                                             string="Promotion/Demotion History")
    disciplinary_record_ids = fields.One2many('bay.hr.employee.disciplinary.record.history', 'employee_id',
                                              string="Disciplinary Record")
    job_separation_ids = fields.One2many('bay.hr.employee.job.separation', 'employee_id', string="Job Separation")
