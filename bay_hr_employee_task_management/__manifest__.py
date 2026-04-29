# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Bay HR Employee Task Management',
    'version': '1.1',
    'website': '',
    'category': 'HR Employee',
    'sequence': 100,
    'summary': 'Organize and schedule your Task ',
    'depends': [
        'bay_hr_employee'
    ],
    'description': "",
    'data': [
        #'security/project_security.xml',
        'security/ir.model.access.csv',

        'views/menu_views.xml',

        'views/employee_task_management_views.xml',
    ],
    'demo': [],
    'test': [
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
