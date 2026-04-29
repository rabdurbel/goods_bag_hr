{
    'name': 'Approval Module',
    'version': '13.0.0',
    'category': 'Tools',
    'summary': 'Approval Settings',
    'description': """
    All the common master information
    This module manages the all the approval information.
    """,
    'author': "Arjun Baidya",
    'website': "",
    'depends': ['base', 'hr', 'hr_holidays', 'employee_late', 'hr_attendance', 'hr_payroll_community', 'bay_hr_employee_task_management'],
    'data': [
        'security/ir.model.access.csv',
        'security/group_role.xml',
        'views/employee_view_inherit.xml',
        'views/menu_hide_group.xml',
    ],
    'images': [],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'qweb': [
    ],
}
