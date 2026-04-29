# coding=utf-8
from odoo import models, api


class HREmployeeRequisitionPrint(models.AbstractModel):
    """ HR Employee Requisition Print Report """

    _name = 'report.bay_hr_employee_requisition.hr_emp_rec_print'

    # @api.model
    # def _get_report_values(self, docids, data=None):
    #     """ Render report with sql
    #         @:param docids
    #         @:param data
    #      """
    #     report_obj = self.env['report']
    #     report = report_obj._get_report_from_name('bay_hr_employee_requisition.hr_emp_rec_print')
    #     docargs = {
    #         'doc_ids': docids,
    #         'doc_model': report.model,
    #         'docs': data['ids'],
    #         'other': data['other'],
    #     }
    #     return report_obj.render('bay_hr_employee_requisition.hr_emp_rec_print', docargs)

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['bay.hr.employee.requisition'].browse(docids)
        return {
            'doc_ids': docs.ids,
            'doc_model': 'bay.hr.employee.requisition',
            'data': data['ids'],
            'other': data['other'],
            'docs': docs,
        }
