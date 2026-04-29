from odoo import fields, models


class ReportView(models.Model):
    _name = "report.view"
    _description = "it is for Report model view"

    report = fields.Char(string="Report")
