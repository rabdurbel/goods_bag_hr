# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Bay HR Employee Task',
    'version': '1.1',
    'website': 'https://www.odoo.com/page/project-management',
    'category': 'HR Employee',
    'sequence': 100,
    'summary': 'Organize and schedule your Task ',
    'depends': [
        'bay_hr_employee',"mail", "rating"
    ],
    'description': "",
    'data': [
        #'security/project_security.xml',
        'security/ir.model.access.csv',
        #'report/project_report_views.xml',
        #'views/analytic_views.xml',
        #'views/rating_views.xml',
        'views/employee_task_views.xml',
        #'views/inherited_hr_employee_views.xml',
        #'views/res_partner_views.xml',
        #'views/res_config_settings_views.xml',
        #'views/mail_activity_views.xml',
        #'views/project_assets.xml',
        #'views/project_portal_templates.xml',
        #'views/project_rating_templates.xml',
        #'data/project_mail_template_data.xml',
        #'data/project_data.xml',
    ],
    'demo': [],
    'test': [
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
