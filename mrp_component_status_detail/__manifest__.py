{
    'name': 'MRP Component Status Detail',
    'version': '16.0.1.0.0',
    'summary': '6 Level Detail Status for MRP Components',
    'description': """
        Menambahkan badge status 6 level (Ready, Partial, On the Way, Need SPB, Incoming, Out of Stock) 
        di baris komponen Manufacturing Order untuk memudahkan tim produksi.
    """,
    'category': 'Manufacturing/Manufacturing',
    'author': 'DPS',
    'depends': ['mrp', 'stock', 'purchase_request'],
    'data': [
        'views/mrp_production_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}