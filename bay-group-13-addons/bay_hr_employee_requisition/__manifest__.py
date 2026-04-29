# coding=utf-8
##############################################################################
#
#    ODOO, Open Source Management Solution
#    Copyright (C) 2018 BayIT and System Ltd.
#
##############################################################################

{
    'name': "Bay HR Employee Requisition",
    'version': '1.0',
    'author': 'BayIT',
    'category': 'Employee Recruitment',
    'website': 'http://www.bayit.co',
    'summary': 'Employee Recruitment Requisition Module',
    'description': """
        Through this module eligible employee can make requisition to recruit new employee.
    """,
    'depends': ['bay_hr_employee'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/inherited_hr_employee_inherit_bay_hr_employee_requisition_views.xml',
        'views/employee_requisition_views.xml',
        # 'reports/report.xml',
        'reports/hr_employee_requisition_print_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
