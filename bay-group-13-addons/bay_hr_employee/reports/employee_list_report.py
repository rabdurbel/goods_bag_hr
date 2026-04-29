# coding=utf-8
from odoo import fields, models, api, tools


class EmployeeList(models.Model):
    """ List View of Employee """
    _name = 'hr.employee.list'
    _auto = False

    employee_id = fields.Many2one('hr.employee', string="Employee Name", required=True)
    master_id = fields.Char(string="Master ID", related='employee_id.identification_id')
    
    designation_id = fields.Many2one('hr.job', string="Designation", required=True)
    department_id = fields.Many2one('hr.department', string="Department", required=True)
    contact_no = fields.Char(string="Contact Number", size=50)
    email = fields.Char(string='Email', size=100)

    # @api.model_cr
    def init(self):
        tools.drop_view_if_exists(self._cr, 'hr_employee_list')
        self._cr.execute("""
            CREATE OR REPLACE VIEW hr_employee_list AS (
                SELECT
                    row_number() OVER () as id,
                    --emp.name_related AS name,
                    emp.id AS employee_id,
                    hj.id AS designation_id,
                    hd.id AS department_id,
                    emp.mobile_phone AS contact_no,
                    emp.work_email AS email
                FROM
                    hr_employee AS emp
                    LEFT JOIN hr_job AS hj ON hj.id = emp.job_id
                    LEFT JOIN hr_department AS hd ON hd.id = emp.department_id
                ORDER BY
                    employee_id
            )
        """)

    @api.model
    def action_generate_employee_list_report(self):
        """ Action Method """
        tools.drop_view_if_exists(self._cr, 'hr_employee_list')
        self._cr.execute("""
            CREATE OR REPLACE VIEW hr_employee_list AS (
                SELECT
                    row_number() OVER () as id,
                    --emp.name_related AS name,
                    emp.id AS employee_id,
                    hj.id AS designation_id,
                    hd.id AS department_id,
                    emp.mobile_phone AS contact_no,
                    emp.work_email AS email
                FROM
                    hr_employee AS emp
                    LEFT JOIN hr_job AS hj ON hj.id = emp.job_id
                    LEFT JOIN hr_department AS hd ON hd.id = emp.department_id
                ORDER BY
                    employee_id
            )
        """)

        IrModelData = self.env['ir.model.data']
        tree_view_id = IrModelData.xmlid_to_res_id('bay_hr_employee.employee_list_report_view_tree')
        actionObject = IrModelData.xmlid_to_object('bay_hr_employee.employee_list_report_action')

        action = actionObject.read(
            ['name', 'help', 'res_model', 'target', 'domain', 'context', 'type', 'search_view_id'])
        if not action:
            action = {}
        else:
            action = action[0]
        return {
            'type': 'ir.actions.act_window',
            'name': 'Employee List',
            'view_type': 'form',
            'view_mode': 'tree',
            'res_model': 'hr.employee.list',
            'views': [(tree_view_id, 'tree')],
            'target': 'current'
        }
