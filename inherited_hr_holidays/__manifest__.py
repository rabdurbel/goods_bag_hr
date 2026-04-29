{
    'name': 'Inherited Time off',
    'author': 'Bay IT',
    'version': '1.0',
    'category': 'HR Employee',
     'category': 'Human Resources/Time Off',
    'summary': 'Allocate time off and follow time off requests',
    'depends': ['bay_hr_employee','hr_holidays'],
    'data': [

        'security/ir.model.access.csv',
        'views/inherited_hr_leave_views.xml',
        'views/inherited_hr_leave_allocation_views.xml',
        'views/public_holiday_menu_inherit.xml'
    ],
    'images': [],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False
}
