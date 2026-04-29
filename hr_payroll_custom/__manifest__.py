# -*- coding: utf-8 -*-

{
    'name': 'Odoo13 HR Payroll Custom',
    'category': 'Generic Modules/Human Resources',
    'version': '13.0.1.0.0',
    'author': 'Arjun Baidya',
    'company': '',
    'maintainer': 'Arjun Baidya',
    'website': '',
    'summary': 'Manage your employee payroll records',
    # 'images': ['static/description/banner.gif'],
    'description': "Odoo 13 Payroll, Payroll, Odoo 13,Odoo Payroll, payroll custom",
    'depends': [
        'hr_contract',
        'hr_holidays',
        'hr_contract_types',
        'hr_payroll_community'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/hr_contract_inherit.xml',
        'views/hr_payslip_inherit.xml',
        'views/factory_worker_payroll_setup.xml',
        'views/goodsbag_factory_worker_payroll_setup.xml',
        'wizard/monthly_salary_report.xml'

    ],
    'license': 'AGPL-3',
    'installable': True,
    'application': True,
    'auto_install': False
}
