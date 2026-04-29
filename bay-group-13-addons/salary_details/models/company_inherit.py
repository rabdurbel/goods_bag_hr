from odoo import models, fields, api


class CompanyInherit(models.Model):
    _inherit = 'res.company'

    bank_name = fields.Char(string="Bank Name")
    bank_branch = fields.Char(string="Bank Branch")
    bank_address = fields.Char(string="Bank Address")
    account_name = fields.Char(string="Account Name")
    account_number = fields.Char(string="Account Number")
    signatory_designation = fields.Char(string="Signatory Designation")
    signatory = fields.Many2one('hr.employee', string="Signatory")
    signatory_two = fields.Many2one('hr.employee', string="Signatory Two")
    forward_signatory_one = fields.Many2one('hr.employee', string="Signatory One")
    forward_signatory_two = fields.Many2one('hr.employee', string="Signatory Two")
    forward_signatory_designation_one_name = fields.Char(string="Signatory Name One")
    forward_signatory_designation_one = fields.Char(string="Forwarding Signatory Desig.")
    forward_signatory_designation_two_name = fields.Char(string="Signatory Name Two")
    forward_signatory_designation_two = fields.Char(string="F Signatory Desig. Two")

