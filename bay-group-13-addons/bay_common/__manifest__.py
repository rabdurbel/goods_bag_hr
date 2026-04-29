{
    'name': 'Bay Common Module',
    'version': '1.0',
    'category': 'Tools',
    'summary': 'Common Settings',
    'description': """
    All the common master information
    This module manages the all the common master information.
    """,
    'author': "BayIT",
    'website': "http://www.BayIT.co",    
    'depends': ['base'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/menu_views.xml',
        'views/inherited_res_company_inherit_common_views.xml',
        'views/division_data.xml',
        # 'views/district_data.xml',
        # 'views/thana_data.xml',
        'views/division_views.xml',
        'views/district_views.xml',
        'views/thana_views.xml',
        'views/store_zone_views.xml',
        'views/company_unit_views.xml',
    ],
    'images': [],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'qweb': [
    ],
}
