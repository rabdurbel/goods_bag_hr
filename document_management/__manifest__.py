# __manifest__.py
{
    'name': 'Custom Document Management',
    'version': '13.0.0.0',
    'category': 'Document',
    'summary': 'Manage all types of documents within the company.',
    'author': 'Arjun Baidya',
    'depends': ['base', 'mail', 'hr'],
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'views/document_management_views.xml',
        'views/document_type_views.xml',
        'views/menu_items.xml',
    ],
    'installable': True,
    'application': True,
}
