{
    'name': "Employee Leave Custom",
    'author': "Arjun Baidya",
    'version': '13.0.0',
    'category': 'Human Resources',
    'website': 'http://www.bayit.co',
    'summary': "Leave custom features",
    'depends': [
        'base',
        'hr_holidays',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/inherit_timeoff_menu_rename.xml',
        'views/leave_allocation_inherit.xml',
        'views/leave_inherit.xml',
        'views/leave_policy.xml',
        'wizard/bulk_leave_allocation.xml',
        'wizard/leave_check.xml',
        'views/menu_inherit.xml',
        'views/earn_leave_config.xml',
        'views/assets.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
