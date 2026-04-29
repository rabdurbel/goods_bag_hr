{
    'name': 'Bay Employee Letters',
    'author': 'Bay IT',
    'version': '1.0',
    'category': 'HR Employee',
    'summary': 'Letter format for HR',
    'description': """
        Issued letter format for HR, which send to employee on different purposes
    """,
    'depends': ['bay_hr_employee'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/letter_template_views.xml',
        'views/employee_letters_views.xml',
        'views/inherited_hr_employee_views.xml',
        'reports/employee_letter_without_letter_head_report_views.xml',
        'reports/employee_letter_with_letter_head_report_views.xml',
        
    ],
    'images': [],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False
}
