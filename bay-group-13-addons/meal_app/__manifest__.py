
{
    'name': "Meal Management",
    'author': "Arjun Baidya",
    'version': '13.0.0',
    'category': 'Human Resources',
    'website': '',
    'summary': "meal portal",
    'depends': [
        'base',
        'hr',
        'bay_hr_employee'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/meal.xml',

    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
