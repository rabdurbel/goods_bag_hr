# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Odoo Notice Board',
    'version': '13.0.0.1',
    'author': 'Arjun Baidya',
    'summary': 'A platform for communication and sharing important information.',
    'sequence': 1,
    'description': """ The Odoo Notice Board module simplifies internal communication, allowing you to 
    share announcements and messages broadly or to specific groups within your organization, enhancing 
    communication flexibility.
     """,
    'category': 'Services/Tool',
    'website': 'https://www.arjunbaidya.com',
    'support': 'arjun.chandra.baidya.com',
    'depends': [
        'mail',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/data.xml',
        # 'security/security.xml',
        'views/odx_notice.xml',
        'views/configuration.xml',
        "views/asset_views.xml",
        'views/odx_notice_board_view.xml',
        'views/menus.xml',
        'wizard/send_notice.xml',
    ],
    'demo': [

    ],
    'qweb': [

    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
    'images': ['static/description/noticeboard.gif'],
}
