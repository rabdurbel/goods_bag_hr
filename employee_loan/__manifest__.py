{
    'name': "Employee Loan",
    'author': "Arjun Baidya",
    'version': '13.0.0',
    'category': 'Human Resources',
    'website': '',
    'summary': "Employee Loan management",
    'depends': [
        'base',
        'hr',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/loan_request.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
