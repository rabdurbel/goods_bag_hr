# coding=utf-8
{
    'name': "Bay HR Employee Action",
    'author': "BayIT",
    'version': '0.1',
    'category': 'Employee History',
    'website': 'http://www.bayit.co',
    'summary': "Keep record of employee transfer, promotion/demotion or any others disciplinary action",
    'depends': [
        'bay_hr_employee',
        'meal_app'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/bay_hr_employee_disciplinary_type_views.xml',
        'views/inherited_hr_employee_inherit_bay_hr_employee_action_views.xml',
        'views/bay_hr_employee_job_separation_type_views.xml',
        'views/transfer_promotion_demotion_history_views.xml',

    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
