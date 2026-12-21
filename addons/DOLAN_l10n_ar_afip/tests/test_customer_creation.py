from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestCustomerCreation(TransactionCase):
    def test_missing_customer_fields_together(self):
        partner = self.env['res.partner'].with_context(res_partner_search_mode='customer')
        with self.assertRaises(ValidationError) as error:
            partner.create({
                'country_id': self.env.ref('base.ar').id,
                'name': 'Cliente incompleto',
                'l10n_ar_afip_responsibility_type_id': False,
                'l10n_latam_identification_type_id': False,
                'vat': False,
            })
        for label in ('responsabilidad', 'identificación', 'CUIT'):
            self.assertIn(label, str(error.exception))

    def test_customer_cuit(self):
        data = {
            'name': 'Cliente',
            'l10n_ar_afip_responsibility_type_id': self.env['l10n_ar.afip.responsibility.type'].search(
                [('code', '=', '1')], limit=1
            ).id,
            'l10n_latam_identification_type_id': self.env['l10n_latam.identification.type'].search(
                [('l10n_ar_afip_code', '=', '80')], limit=1
            ).id,
            'vat': '20-12345678-6',
        }
        check = self.env['res.partner']._dolan_check_customer_data
        check(data)
        with self.assertRaisesRegex(ValidationError, 'CUIT'):
            check(dict(data, vat='20-12345678-7'))
