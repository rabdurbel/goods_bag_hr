from odoo import fields, models, api


class FactoryWorkerPayrollSetup(models.Model):
    _name = 'goodsbag.worker.payroll.setting'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "GoodsBag Worker salary breakdown"
    _rec_name = "job_grade"

    job_grade = fields.Many2one('hr.job.grade', string="Job Grade")
    house_rent_percent = fields.Integer(string="House Rent%")
    food_allowance = fields.Float(string="Food Allowance")
    transport = fields.Float(string="Transport")
    medical = fields.Float(string="Medical")
