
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
        'bay_hr_employee',
        'approval_module'
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/group_access.xml',
        'views/meal.xml',
        'views/meal_portal_template.xml',
        'views/employee_meal_post.xml',
        'views/meal_config.xml',
		'views/comapny_meal.xml',
        'wizard/guest_meal.xml',
        'wizard/meal_report.xml',
        'wizard/employee_meal.xml',
        'wizard/meal_monthly_report.xml',
        'reports/meal_token.xml',
        'reports/meal_report.xml',
        'reports/employee_meal_report.xml',
        'reports/monthly_meal_report.xml',

],
    'installable': True,
    'application': True,
    'auto_install': False
}
