{
    'name': "Salary Details",
    'author': "Arjun Baidya",
    'version': '13.0.0',
    'category': 'Human Resources',
    'website': '',
    'summary': "Salary Details",
    'depends': [
        'base',
        'web',
        'corporate_hr_reports',
        'hr',
        'approval_module',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/salary_details.xml',
        'views/company_inherit.xml',
        'views/menu.xml',

    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
