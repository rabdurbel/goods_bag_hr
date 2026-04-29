{
    'name' : 'Bay Merchandising',
    'summary': """
        Bay Stock Location is the hearth of the Industry.
    """,

    'description': """
        Bay Merchandising and Stock location based on stock module
    """,

    'author': "BayIT",
    'website': "http://www.BayIT.co",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/master/openerp/addons/base/module/module_data.xml
    # for the full list
    'category': 'Inventory',
    'version': '1.0',

    # any module necessary for this one to work correctly
    'depends': ['bay_common', 'stock'],

    # always loaded
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/menu_views.xml',
        #'views/store_grade_views.xml',
        #'views/store_classification_views.xml',
        #'views/store_classification_grade_views.xml',
        #'views/store_distribution_grade_views.xml',
        #'views/supplier_type_views.xml',
        #'views/inherited_res_partner_inherit_merchandising_views.xml',
        #'views/supplier_grade_views.xml',
        #'views/supplier_speciality_views.xml',
        #'views/supplier_source_views.xml',
        #'views/supplier_capacity_views.xml',
        'views/shop_type_views.xml',
#         'views/shop_type_data.xml',
#         'views/store_views.xml',
        #'views/store_sequence_views.xml',
        'views/landowner_details_views.xml',
        'views/store_godown_views.xml',
        'views/godown_owner_details_views.xml',
        'views/inherited_stock_location_inherit_store_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False
}