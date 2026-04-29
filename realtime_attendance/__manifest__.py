{
    'name': "RealTime Attendance",
    'author': "Arjun Baidya",
    'version': '13.0.0',
    'category': 'Human Resources',
    'website': '',
    'summary': "Employee RealTime Attendance",
    'depends': [
        'base',
        'hr',
        'hr_attendance',
        'approval_module'
    ],
    'data': [
        'security/ir.model.access.csv',
        "data/realtime_attendance_scheduler.xml",
        # 'views/attendance.xml',
        'views/attendance_credentials.xml',
        # 'views/groupby_attendance.xml',
        'wizard/missing_attendance.xml',
        'wizard/missing_attendance_individual.xml'
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}
