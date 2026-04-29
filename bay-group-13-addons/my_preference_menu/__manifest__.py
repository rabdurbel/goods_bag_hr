# -*- coding: utf-8 -*-
{
    'name': 'My Preference Menu',
    'version': '1.0',
    'category': 'Tools',
    'sequence': 1,
    'summary': 'Custom unused menus from Users Preference Menu',
    'description': """Custom Preference Menu""",
    'author': "BayIT",
    'website': "http://www.bayit.co",
    'depends': ['web'],
    'images':[
            'static/description/pref.jpg'],
    'data': [
        'views/login_template.xml'
    ],
    'demo_xml': [],
    'qweb': ['static/src/xml/template.xml'],
    'installable': True,
    'application': True,
    'auto_install': False,
}


# {
#     'name': "My Preference",
#     
#     'summary': """
#         Edit my preference module""",
# 
#     'description': """
#         This module is to display and edit more user information in preference menu
#     """,
# 
#     'author': "BayIT",
#     'website': "http://www.bayit.co",
# 
#     'category': 'Tools',
#     'version': '0.1',
#     'images':[
#         'static/description/pref.jpg'],
#       
#     'depends': ['base'],
# 
#     'data': [
#         #'views/views.xml',
#     ],
# }
