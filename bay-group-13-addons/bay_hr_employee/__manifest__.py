
{
    'name': "Bay HR Employee",
    'author': "BayIT",
    'version': '0.1',
    'category': 'Employee Information',
    'website': 'http://www.bayit.co',
    'summary': "Customization of 'hr_employee' module",
    'depends': [
        'bay_merchandising',
        'hr_contract',
        'hr_skills',
    ],#hr include in hr_contract, base include in bay_common
    'data': [
        'data/bay_hr_resume_data.xml',
        'data/sequence.xml',
        'security/ir.model.access.csv',
        'views/menu_views.xml',
        'views/hr_employee_contact_relation_view.xml',
        'reports/hr_employee_badge_custom.xml',
        'views/inherited_hr_employee_views.xml',
        'views/probation_period_views.xml',
        'views/hr_employee_type_view.xml',
        'views/hr_bank_views.xml',
        # 'reports/employee_list_report_views.xml',
        # 'views/inherited_hr_department_views.xml',
        'views/hr_job_level_views.xml',
        'views/hr_job_grade_type_views.xml',
        'views/hr_job_grade_views.xml',
        'views/hr_designation_job_grade_views.xml',
        'reports/employee_details_report_view.xml',
        'views/inherited_hr_resume_line_views.xml',
        'views/hr_documents_view.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
