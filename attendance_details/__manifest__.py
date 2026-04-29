{
    'name': "Attendance Details",
    'author': "Arjun Baidya",
    'version': '13.0.0',
    'sequence': 5,
    'category': 'Human Resources',
    'website': '',
    'summary': "Attendance Details",
    'depends': [
        'base',
        'corporate_hr_reports',
        'hr',
        'hr_attendance',
        'approval_module'
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/attendance_security.xml',
        'views/attendance_details.xml',
        'views/employee_inherit.xml',
        'views/employee_shift.xml',
        'views/employee_ot.xml',
        'wizard/ot_generate_from_attendance.xml',
        'views/menu.xml',
        'views/attendance_inherit.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
