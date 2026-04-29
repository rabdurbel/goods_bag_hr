{
    'name': 'Bay HR Recruitment',
    'version': '1.0',
    'category': 'HR Employee',
    'summary': """Inherited Bay HR Recruitment (Inherited HR Applicant). HR Recruitment module designed to customize the whole recruitment process.""",
    'description': """Inherited Bay HR Recruitment (Inherited HR Applicant). HR Recruitment module designed to customize the whole recruitment process.""",
    
    'author': "BayIT",
    'website': "http://www.BayIT.co",
    'images': [
        'static/src/img/Bay_Logo.png',
    ],
    'depends': ['bay_hr_employee', 'hr_recruitment'],
    'data': [
        # general views
        'security/ir.model.access.csv',
        'reports/hr_application_form_report_view.xml',
        'views/inherited_hr_applicant.xml',

        # report and wizards views
        
    ],
    'demo': [],
    'installable': True,
    'application': True,
}
