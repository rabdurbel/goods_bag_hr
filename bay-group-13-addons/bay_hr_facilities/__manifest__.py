# coding=utf-8
##############################################################################
#
#    ODOO, Open Source Management Solution
#    Copyright (C) 2018 BayIT and System Ltd.
#
##############################################################################

{
    'name': "Bay HR Facilities",
    'version': '1.0',
    'author': 'BayIT',
    'category': 'HR Employee',
    'website': 'http://www.bayit.co',
    'summary': 'Employee Facility tracking module',
    'description': """""",
    'depends': ['bay_hr_employee'],
    'data': [
        'security/ir.model.access.csv',
        'views/particulars_views.xml',
        'views/inherited_hr_employee_inherit_bay_hr_facilities.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
