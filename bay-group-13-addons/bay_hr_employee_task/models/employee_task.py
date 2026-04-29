# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models, tools, SUPERUSER_ID, _
from odoo.exceptions import UserError, AccessError, ValidationError
from odoo.tools.safe_eval import safe_eval

import datetime
from odoo.tools.misc import format_date


class EmployeeTask(models.Model):
    _name = "hr.employee.task"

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
    _inherit = ['mail.thread.cc', 'mail.activity.mixin', 'rating.mixin']
    _mail_post_access = 'read'
    _order = "priority desc, sequence, id desc"
    _check_company_auto = True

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
    user_id = fields.Many2one('res.users', string='Assigned to', default=lambda self: self.env.uid, index=True,
                              tracking=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    active = fields.Boolean(default=True)
    name = fields.Char(string='Title', tracking=True, required=True, index=True)
    description = fields.Html(string='Description')
    priority = fields.Selection([
        ('0', 'Normal'),
        ('1', 'Important'),
    ], default='0', index=True, string="Priority")
    sequence = fields.Integer(string='Sequence', index=True, default=10,
                              help="Gives the sequence order when displaying a list of tasks.")
    stage_id = fields.Many2one('hr.employee.task.type', string='Stage', ondelete='restrict', tracking=True, index=True,
                               copy=False)
    kanban_state = fields.Selection([
        ('normal', 'Grey'),
        ('done', 'Green'),
        ('blocked', 'Red')], string='Kanban State',
        copy=False, default='normal', required=True)
    kanban_state_label = fields.Char(compute='_compute_kanban_state_label', string='Kanban State Label', tracking=True)
    create_date = fields.Datetime("Created On", readonly=True, index=True)
    write_date = fields.Datetime("Last Updated On", readonly=True, index=True)
    date_end = fields.Datetime(string='Ending Date', index=True, copy=False)
    date_assign = fields.Datetime(string='Assigning Date', index=True, copy=False, readonly=True)
    date_deadline = fields.Date(string='Deadline', index=True, copy=False, tracking=True)
    date_deadline_formatted = fields.Char(compute='_compute_date_deadline_formatted')
    date_last_stage_update = fields.Datetime(string='Last Stage Update',
                                             index=True,
                                             copy=False,
                                             readonly=True)

    planned_hours = fields.Float("Planned Hours",
                                 help='It is the time planned to achieve the task. If this document has sub-tasks, it means the time needed to achieve this tasks and its childs.',
                                 tracking=True)
    subtask_planned_hours = fields.Float("Subtasks", compute='_compute_subtask_planned_hours',
                                         help="Computed using sum of hours planned of all subtasks created from main task. Usually these hours are less or equal to the Planned Hours (of main task).")

    color = fields.Integer(string='Color Index')
    user_email = fields.Char(related='user_id.email', string='User Email', readonly=True, related_sudo=False)

    legend_blocked = fields.Char(related='stage_id.legend_blocked', string='Kanban Blocked Explanation', readonly=True,
                                 related_sudo=False)
    legend_done = fields.Char(related='stage_id.legend_done', string='Kanban Valid Explanation', readonly=True,
                              related_sudo=False)
    legend_normal = fields.Char(related='stage_id.legend_normal', string='Kanban Ongoing Explanation', readonly=True,
                                related_sudo=False)
    email_from = fields.Char(string='Email', help="These people will receive email.", index=True)
    # Computed field about working time elapsed between record creation and assignation/closing.
    working_hours_open = fields.Float(compute='_compute_elapsed', string='Working hours to assign', store=True,
                                      group_operator="avg")
    working_hours_close = fields.Float(compute='_compute_elapsed', string='Working hours to close', store=True,
                                       group_operator="avg")
    working_days_open = fields.Float(compute='_compute_elapsed', string='Working days to assign', store=True,
                                     group_operator="avg")
    working_days_close = fields.Float(compute='_compute_elapsed', string='Working days to close', store=True,
                                      group_operator="avg")
    # customer portal: include comment and incoming emails in communication history
    website_message_ids = fields.One2many(
        domain=lambda self: [('model', '=', self._name), ('message_type', 'in', ['email', 'comment'])])

    @api.depends('date_deadline')
    def _compute_date_deadline_formatted(self):
        for task in self:
            task.date_deadline_formatted = format_date(self.env, task.date_deadline) if task.date_deadline else None

    @api.depends('create_date', 'date_end', 'date_assign')
    def _compute_elapsed(self):
        task_linked_to_calendar = self.filtered(
            lambda task: task.employee_id.resource_calendar_id and task.create_date
        )
        for task in task_linked_to_calendar:
            dt_create_date = fields.Datetime.from_string(task.create_date)

            if task.date_assign:
                dt_date_assign = fields.Datetime.from_string(task.date_assign)
                duration_data = task.employee_id.resource_calendar_id.get_work_duration_data(dt_create_date,
                                                                                             dt_date_assign,
                                                                                             compute_leaves=True)
                task.working_hours_open = duration_data['hours']
                task.working_days_open = duration_data['days']
            else:
                task.working_hours_open = 0.0
                task.working_days_open = 0.0

            if task.date_end:
                dt_date_end = fields.Datetime.from_string(task.date_end)
                duration_data = task.employee_id.resource_calendar_id.get_work_duration_data(dt_create_date,
                                                                                             dt_date_end,
                                                                                             compute_leaves=True)
                task.working_hours_close = duration_data['hours']
                task.working_days_close = duration_data['days']
            else:
                task.working_hours_close = 0.0
                task.working_days_close = 0.0

        (self - task_linked_to_calendar).update(dict.fromkeys(
            ['working_hours_open', 'working_hours_close', 'working_days_open', 'working_days_close'], 0.0))

    @api.depends('stage_id', 'kanban_state')
    def _compute_kanban_state_label(self):
        for task in self:
            if task.kanban_state == 'normal':
                task.kanban_state_label = task.legend_normal
            elif task.kanban_state == 'blocked':
                task.kanban_state_label = task.legend_blocked
            else:
                task.kanban_state_label = task.legend_done

    def _compute_access_url(self):
        super(Task, self)._compute_access_url()
        for task in self:
            task.access_url = '/my/task/%s' % task.id

    def _compute_access_warning(self):
        super(Task, self)._compute_access_warning()
        for task in self.filtered(lambda x: x.employee_id.privacy_visibility != 'portal'):
            task.access_warning = _(
                "The task cannot be shared with the recipient(s) because the privacy of the project is too restricted. Set the privacy of the project to 'Visible by following customers' in order to make it accessible by the recipient(s).")

    #     @api.depends('child_ids.planned_hours')
    #     def _compute_subtask_planned_hours(self):
    #         for task in self:
    #             task.subtask_planned_hours = sum(task.child_ids.mapped('planned_hours'))

    #     @api.depends('child_ids')
    #     def _compute_subtask_count(self):
    #         """ Note: since we accept only one level subtask, we can use a read_group here """
    #         task_data = self.env['project.task'].read_group([('parent_id', 'in', self.ids)], ['parent_id'], ['parent_id'])
    #         mapping = dict((data['parent_id'][0], data['parent_id_count']) for data in task_data)
    #         for task in self:
    #             task.subtask_count = mapping.get(task.id, 0)

    #     @api.onchange('partner_id')
    #     def _onchange_partner_id(self):
    #         self.email_from = self.partner_id.email

    #     @api.onchange('parent_id')
    #     def _onchange_parent_id(self):
    #         if self.parent_id:
    #             for field_name, value in self._subtask_values_from_parent(self.parent_id.id).items():
    #                 if not self[field_name]:
    #                     self[field_name] = value

    #     @api.onchange('company_id')
    #     def _onchange_task_company(self):
    #         if self.project_id.company_id != self.company_id:
    #             self.project_id = False

    #     @api.constrains('parent_id', 'child_ids')
    #     def _check_subtask_level(self):
    #         for task in self:
    #             if task.parent_id and task.child_ids:
    #                 raise ValidationError(_('Task %s cannot have several subtask levels.' % (task.name,)))

    #     @api.returns('self', lambda value: value.id)
    #     def copy(self, default=None):
    #         if default is None:
    #             default = {}
    #         if not default.get('name'):
    #             default['name'] = _("%s (copy)") % self.name
    #         return super(Task, self).copy(default)

    #     @api.constrains('parent_id')
    #     def _check_parent_id(self):
    #         for task in self:
    #             if not task._check_recursion():
    #                 raise ValidationError(_('Error! You cannot create recursive hierarchy of task(s).'))

    #     @api.model
    #     def get_empty_list_help(self, help):
    #         tname = _("task")
    #         project_id = self.env.context.get('default_employee_id', False)
    #         if project_id:
    #             name = self.env['hr.employee'].browse(project_id).label_tasks
    #             if name: tname = name.lower()
    #
    #         self = self.with_context(
    #             empty_list_help_id=self.env.context.get('default_employee_id'),
    #             empty_list_help_model='hr.employee',
    #             empty_list_help_document_name=tname,
    #         )
    #         return super(Task, self).get_empty_list_help(help)

    # ----------------------------------------
    # Case management
    # ----------------------------------------

    #     def stage_find(self, section_id, domain=[], order='sequence'):
    #         """ Override of the base.stage method
    #             Parameter of the stage search taken from the lead:
    #             - section_id: if set, stages must belong to this section or
    #               be a default stage; if not set, stages must be default
    #               stages
    #         """
    #         # collect all section_ids
    #         section_ids = []
    #         if section_id:
    #             section_ids.append(section_id)
    #         section_ids.extend(self.mapped('project_id').ids)
    #         search_domain = []
    #         if section_ids:
    #             search_domain = [('|')] * (len(section_ids) - 1)
    #             for section_id in section_ids:
    #                 search_domain.append(('project_ids', '=', section_id))
    #         search_domain += list(domain)
    #         # perform search, return the first found
    #         return self.env['project.task.type'].search(search_domain, order=order, limit=1).id

    # ------------------------------------------------
    # CRUD overrides
    # ------------------------------------------------

    #     @api.model
    #     def create(self, vals):
    #         # context: no_log, because subtype already handle this
    #         context = dict(self.env.context)
    #         # user_id change: update date_assign
    #         if vals.get('user_id'):
    #             vals['date_assign'] = fields.Datetime.now()
    #         # Stage change: Update date_end if folded stage and date_last_stage_update
    #         if vals.get('stage_id'):
    #             vals.update(self.update_date_end(vals['stage_id']))
    #             vals['date_last_stage_update'] = fields.Datetime.now()
    #         # substask default values
    #         if vals.get('parent_id'):
    #             for fname, value in self._subtask_values_from_parent(vals['parent_id']).items():
    #                 if fname not in vals:
    #                     vals[fname] = value
    #         task = super(Task, self.with_context(context)).create(vals)
    #         return task
    #
    #     def write(self, vals):
    #         now = fields.Datetime.now()
    #         # stage change: update date_last_stage_update
    #         if 'stage_id' in vals:
    #             vals.update(self.update_date_end(vals['stage_id']))
    #             vals['date_last_stage_update'] = now
    #             # reset kanban state when changing stage
    #             if 'kanban_state' not in vals:
    #                 vals['kanban_state'] = 'normal'
    #         # user_id change: update date_assign
    #         if vals.get('user_id') and 'date_assign' not in vals:
    #             vals['date_assign'] = now
    #
    #         result = super(Task, self).write(vals)
    #         # rating on stage
    #         if 'stage_id' in vals and vals.get('stage_id'):
    #             self.filtered(lambda x: x.project_id.rating_status == 'stage')._send_task_rating_mail(force_send=True)
    #         return result

    #     def update_date_end(self, stage_id):
    #         project_task_type = self.env['project.task.type'].browse(stage_id)
    #         if project_task_type.fold:
    #             return {'date_end': fields.Datetime.now()}
    #         return {'date_end': False}

    # ---------------------------------------------------
    # Subtasks
    # ---------------------------------------------------

    #     def _subtask_default_fields(self):
    #         """ Return the list of field name for default value when creating a subtask """
    #         return ['partner_id', 'email_from']
    #
    #     def _subtask_values_from_parent(self, parent_id):
    #         """ Get values for substask implied field of the given"""
    #         result = {}
    #         parent_task = self.env['project.task'].browse(parent_id)
    #         for field_name in self._subtask_default_fields():
    #             result[field_name] = parent_task[field_name]
    #         # special case for the subtask default project
    #         result['project_id'] = parent_task.project_id.subtask_project_id
    #         return self._convert_to_write(result)

    # ---------------------------------------------------
    # Mail gateway
    # ---------------------------------------------------

    #     def _track_template(self, changes):
    #         res = super(Task, self)._track_template(changes)
    #         test_task = self[0]
    #         if 'stage_id' in changes and test_task.stage_id.mail_template_id:
    #             res['stage_id'] = (test_task.stage_id.mail_template_id, {
    #                 'auto_delete_message': True,
    #                 'subtype_id': self.env['ir.model.data'].xmlid_to_res_id('mail.mt_note'),
    #                 'email_layout_xmlid': 'mail.mail_notification_light'
    #             })
    #         return res
    #
    #     def _creation_subtype(self):
    #         return self.env.ref('project.mt_task_new')
    #
    #     def _track_subtype(self, init_values):
    #         self.ensure_one()
    #         if 'kanban_state_label' in init_values and self.kanban_state == 'blocked':
    #             return self.env.ref('project.mt_task_blocked')
    #         elif 'kanban_state_label' in init_values and self.kanban_state == 'done':
    #             return self.env.ref('project.mt_task_ready')
    #         elif 'stage_id' in init_values:
    #             return self.env.ref('project.mt_task_stage')
    #         return super(Task, self)._track_subtype(init_values)
    #
    #     def _notify_get_groups(self):
    #         """ Handle project users and managers recipients that can assign
    #         tasks and create new one directly from notification emails. Also give
    #         access button to portal users and portal customers. If they are notified
    #         they should probably have access to the document. """
    #         groups = super(Task, self)._notify_get_groups()
    #
    #         self.ensure_one()
    #
    #         project_user_group_id = self.env.ref('project.group_project_user').id
    #         new_group = (
    #             'group_project_user',
    #             lambda pdata: pdata['type'] == 'user' and project_user_group_id in pdata['groups'],
    #             {},
    #         )
    #
    #         if not self.user_id and not self.stage_id.fold:
    #             take_action = self._notify_get_action_link('assign')
    #             project_actions = [{'url': take_action, 'title': _('I take it')}]
    #             new_group[2]['actions'] = project_actions
    #
    #         groups = [new_group] + groups
    #
    #         for group_name, group_method, group_data in groups:
    #             if group_name != 'customer':
    #                 group_data['has_button_access'] = True
    #
    #         return groups
    #
    #     def _notify_get_reply_to(self, default=None, records=None, company=None, doc_names=None):
    #         """ Override to set alias of tasks to their project if any. """
    #         aliases = self.sudo().mapped('project_id')._notify_get_reply_to(default=default, records=None, company=company, doc_names=None)
    #         res = {task.id: aliases.get(task.project_id.id) for task in self}
    #         leftover = self.filtered(lambda rec: not rec.project_id)
    #         if leftover:
    #             res.update(super(Task, leftover)._notify_get_reply_to(default=default, records=None, company=company, doc_names=doc_names))
    #         return res
    #
    #     def email_split(self, msg):
    #         email_list = tools.email_split((msg.get('to') or '') + ',' + (msg.get('cc') or ''))
    #         # check left-part is not already an alias
    #         aliases = self.mapped('project_id.alias_name')
    #         return [x for x in email_list if x.split('@')[0] not in aliases]
    #
    #     @api.model
    #     def message_new(self, msg, custom_values=None):
    #         """ Overrides mail_thread message_new that is called by the mailgateway
    #             through message_process.
    #             This override updates the document according to the email.
    #         """
    #         # remove default author when going through the mail gateway. Indeed we
    #         # do not want to explicitly set user_id to False; however we do not
    #         # want the gateway user to be responsible if no other responsible is
    #         # found.
    #         create_context = dict(self.env.context or {})
    #         create_context['default_user_id'] = False
    #         if custom_values is None:
    #             custom_values = {}
    #         defaults = {
    #             'name': msg.get('subject') or _("No Subject"),
    #             'email_from': msg.get('from'),
    #             'planned_hours': 0.0,
    #             'partner_id': msg.get('author_id')
    #         }
    #         defaults.update(custom_values)
    #
    #         task = super(Task, self.with_context(create_context)).message_new(msg, custom_values=defaults)
    #         email_list = task.email_split(msg)
    #         partner_ids = [p.id for p in self.env['mail.thread']._mail_find_partner_from_emails(email_list, records=task, force_create=False) if p]
    #         task.message_subscribe(partner_ids)
    #         return task
    #
    #     def message_update(self, msg, update_vals=None):
    #         """ Override to update the task according to the email. """
    #         email_list = self.email_split(msg)
    #         partner_ids = [p.id for p in self.env['mail.thread']._mail_find_partner_from_emails(email_list, records=self, force_create=False) if p]
    #         self.message_subscribe(partner_ids)
    #         return super(Task, self).message_update(msg, update_vals=update_vals)
    #
    #     def _message_get_suggested_recipients(self):
    #         recipients = super(Task, self)._message_get_suggested_recipients()
    #         for task in self:
    #             if task.partner_id:
    #                 reason = _('Customer Email') if task.partner_id.email else _('Customer')
    #                 task._message_add_suggested_recipient(recipients, partner=task.partner_id, reason=reason)
    #             elif task.email_from:
    #                 task._message_add_suggested_recipient(recipients, email=task.email_from, reason=_('Customer Email'))
    #         return recipients
    #
    #     def _notify_email_header_dict(self):
    #         headers = super(Task, self)._notify_email_header_dict()
    #         if self.project_id:
    #             current_objects = [h for h in headers.get('X-Odoo-Objects', '').split(',') if h]
    #             current_objects.insert(0, 'hr.employee-%s, ' % self.project_id.id)
    #             headers['X-Odoo-Objects'] = ','.join(current_objects)
    #         if self.tag_ids:
    #             headers['X-Odoo-Tags'] = ','.join(self.tag_ids.mapped('name'))
    #         return headers
    #
    #     def _message_post_after_hook(self, message, msg_vals):
    #         if self.email_from and not self.partner_id:
    #             # we consider that posting a message with a specified recipient (not a follower, a specific one)
    #             # on a document without customer means that it was created through the chatter using
    #             # suggested recipients. This heuristic allows to avoid ugly hacks in JS.
    #             new_partner = message.partner_ids.filtered(lambda partner: partner.email == self.email_from)
    #             if new_partner:
    #                 self.search([
    #                     ('partner_id', '=', False),
    #                     ('email_from', '=', new_partner.email),
    #                     ('stage_id.fold', '=', False)]).write({'partner_id': new_partner.id})
    #         return super(Task, self)._message_post_after_hook(message, msg_vals)
    #
    def action_assign_to_me(self):
        self.write({'user_id': self.env.user.id})


#
#     def action_open_parent_task(self):
#         return {
#             'name': _('Parent Task'),
#             'view_mode': 'form',
#             'res_model': 'project.task',
#             'res_id': self.parent_id.id,
#             'type': 'ir.actions.act_window',
#             'context': dict(self._context, create=False)
#         }
# 
#     def action_subtask(self):
#         action = self.env.ref('hr.employee_task_action_sub_task').read()[0]
# 
#         # only display subtasks of current task
#         action['domain'] = [('id', 'child_of', self.id), ('id', '!=', self.id)]
# 
#         # update context, with all default values as 'quick_create' does not contains all field in its view
#         if self._context.get('default_employee_id'):
#             default_project = self.env['hr.employee'].browse(self.env.context['default_employee_id'])
#         else:
#             default_project = self.project_id.subtask_project_id or self.project_id
#         ctx = dict(self.env.context)
#         ctx.update({
#             'default_name': self.env.context.get('name', self.name) + ':',
#             'default_parent_id': self.id,  # will give default subtask field in `default_get`
#             'default_company_id': default_project.company_id.id if default_project else self.env.company.id,
#             'search_default_parent_id': self.id,
#         })
#         parent_values = self._subtask_values_from_parent(self.id)
#         for fname, value in parent_values.items():
#             if 'default_' + fname not in ctx:
#                 ctx['default_' + fname] = value
#         action['context'] = ctx
# 
#         return action
# 
#     # ---------------------------------------------------
#     # Rating business
#     # ---------------------------------------------------
# 
#     def _send_task_rating_mail(self, force_send=False):
#         for task in self:
#             rating_template = task.stage_id.rating_template_id
#             if rating_template:
#                 task.rating_send_request(rating_template, lang=task.partner_id.lang, force_send=force_send)
# 
# 
#     def rating_apply(self, rate, token=None, feedback=None, subtype=None):
#         return super(Task, self).rating_apply(rate, token=token, feedback=feedback, subtype="project.mt_task_rating")


class EmployeeTaskType(models.Model):
    _name = 'hr.employee.task.type'
    _description = 'Task Stage'
    _order = 'sequence, id'

    name = fields.Char(string='Stage Name', required=True, translate=True)
    description = fields.Text(translate=True)
    sequence = fields.Integer(default=1)
    legend_blocked = fields.Char(
        'Red Kanban Label', default=lambda s: _('Blocked'), translate=True, required=True,
        help='Override the default value displayed for the blocked state for kanban selection, when the task or issue is in that stage.')
    legend_done = fields.Char(
        'Green Kanban Label', default=lambda s: _('Ready for Next Stage'), translate=True, required=True,
        help='Override the default value displayed for the done state for kanban selection, when the task or issue is in that stage.')
    legend_normal = fields.Char(
        'Grey Kanban Label', default=lambda s: _('In Progress'), translate=True, required=True,
        help='Override the default value displayed for the normal state for kanban selection, when the task or issue is in that stage.')
    mail_template_id = fields.Many2one(
        'mail.template',
        string='Email Template',
        domain=[('model', '=', 'project.task')],
        help="If set an email will be sent to the customer when the task or issue reaches this step.")
    fold = fields.Boolean(string='Folded in Kanban',
                          help='This stage is folded in the kanban view when there are no records in that stage to display.')
    rating_template_id = fields.Many2one(
        'mail.template',
        string='Rating Email Template',
        domain=[('model', '=', 'project.task')],
        help="If set and if the project's rating configuration is 'Rating when changing stage', then an email will be sent to the customer when the task reaches this step.")
    auto_validation_kanban_state = fields.Boolean('Automatic kanban status', default=False,
                                                  help="Automatically modify the kanban state when the customer replies to the feedback for this stage.\n"
                                                       " * A good feedback from the customer will update the kanban state to 'ready for the new stage' (green bullet).\n"
                                                       " * A medium or a bad feedback will set the kanban state to 'blocked' (red bullet).\n")

    def unlink(self):
        stages = self
        return super(EmployeeTaskType, stages).unlink()
