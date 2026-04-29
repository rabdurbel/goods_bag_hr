# -*- coding: utf-8 -*-
{
    'name': "Employee Movement",

    'summary': """
        Custom Employee Travelling Scheduling & Expenses Tracker.
    """,
    'description': """
        Custom employee travelling scheduling & expenses tracker.
    """,
    'author': "Arjun Baidya",
    'website': "",
    'category': 'Human Resources',
    'version': '13.0.0',

    # any module necessary for this one to work correctly
    'depends': ['bay_hr_employee',],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'views/bay_hr_employee_travelling_view.xml',
        'views/templates.xml',
        'reports/bay_hr_employee_travelling_report.xml'
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
