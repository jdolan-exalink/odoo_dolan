def migrate(cr, version):
    cr.execute("""
        UPDATE res_company
           SET dolan_payment_link_mode = 'none'
         WHERE dolan_payment_link_mode IS DISTINCT FROM 'none'
    """)
