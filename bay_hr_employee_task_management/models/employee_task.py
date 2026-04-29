# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models, tools, SUPERUSER_ID, _
# from odoo.exceptions import UserError, AccessError, ValidationError
# from odoo.tools.safe_eval import safe_eval
#
# import datetime
# from odoo.tools.misc import format_date


class BayEmployeeTask(models.Model):
    _name = "hr.employee.task.management"

    #     @api.model
    #     def _get_employee_msg_notification(self):
    #         user = self.env.user
    #         domain = []
    #
    #         if user:
    #             if self.user_has_groups('base.group_system'):
    #                 pass
    #             else:
    #                 domain.append(('employee_id.user_id.id','=',user.id))
    #
    #         #context = {'claim_receive_product': True}
    #         #--------------
    #         IrModelData = self.env['ir.model.data']
    #         actionObject = IrModelData.xmlid_to_object('cc_employee_notification.action_employee_msg_notification')
    #
    #         tree_view_id = IrModelData.xmlid_to_res_id('cc_employee_notification.employee_notification_tree')
    #         form_view_id = IrModelData.xmlid_to_res_id('cc_employee_notification.employee_notification_form')
    #
    #         action = actionObject.read(['name', 'help', 'res_model', 'target', 'domain', 'context', 'type', 'search_view_id'])
    #         if not action:
    #             action = {}
    #         else:
    #             action = action[0]
    #
    #         return {
    #             'type': 'ir.actions.act_window',
    #             'name': 'Employee Notification',
    #             'view_type': 'form',
    #             'view_mode': 'tree,form',
    #             'res_model': 'employee.msg.notification',
    #             'domain': domain,
    #             'search_view_id':action['search_view_id'],
    #             # if you don't want to specify form for example
    #             # (False, 'form') just pass False
    #             'views': [(tree_view_id, 'tree'),(form_view_id, 'form')],
    #             'target': 'current',
    #             'context': action['context'],
    #             }

    _description = "Task"
    _date_name = "date_assign"

    def _get_default_stage_id(self):
        """ Gives default stage_id """
        employee_id = self.env.context.get('default_employee_id')
        if not employee_id:
            return False
        return self.stage_find(employee_id, [('fold', '=', False)])

    @api.model
    def _default_company_id(self):
        return self.env.company

    employee_id = fields.Many2one('hr.employee', string='Employee')

    user_id = fields.Many2one('res.users', default=lambda self: self.env.uid, index=True, tracking=True)

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    dept_name = fields.Many2one("hr.department", string="Department",
                                # related='employee_id.department_id',
                                store=True)

    designation_id = fields.Many2one('hr.job', string="Designation", required=True)

    task = fields.Text(string='Task', help="Assigned task", index=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('planning', 'Planning'),
        ('assigned', 'Assigned'),
        ('working', 'Working'),
        ('completed', 'Completed'),
        ('cancel', 'Cancel'),
    ], default='draft', required=True)

    planning_by = fields.Many2one('res.users', string="Planning By", required=True)
    assigned_by = fields.Many2one('res.users', string="Assigned By", required=True)

    planned_datetime = fields.Datetime(string='Planning Date/Time', index=True, copy=False)
    assigned_datetime = fields.Datetime(string='Assigning Date/Time', index=True, copy=False)
    start_datetime = fields.Datetime(string='Start Date/Time', index=True, copy=False)
    completed_datetime = fields.Datetime(string='Completed Date/Time', index=True, copy=False)

    completed_hour = fields.Float("Time to Complete in  Hours", help='', tracking=True)

    marking_point = fields.Integer(string='Marking Point')

    employee_note = fields.Text(string='Employee Note', index=True, translate=True)

    comments = fields.Char(string="Comments")

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        """ change job_id and department id and set corresponding value in letter details """
        if self.employee_id:
            self.user_id = self.employee_id.user_id.id
            self.designation_id = self.employee_id.job_id.id
            self.dept_name = self.employee_id.department_id.id
            self.company_id = self.employee_id.company_id

    def action_planning(self):
        """ Send to planning state """
        self.planned_datetime = fields.Datetime.now()
        self.write({'state': 'planning'})

    def action_assigned(self):
        """ Send to confirm state """
        self.assigned_datetime = fields.Datetime.now()
        self.write({'state': 'assigned'})

    def action_working(self):
        """ Send to confirm state """
        self.start_datetime = fields.Datetime.now()
        self.write({'state': 'working'})

    def action_completed(self):
        """ Send to confirm state """
        self.completed_datetime = fields.Datetime.now()
        completed_datetime_diff= self.completed_datetime - self.start_datetime
        self.completed_hour = round(float(completed_datetime_diff.seconds/3600),4)
        self.write({'state': 'completed'})
