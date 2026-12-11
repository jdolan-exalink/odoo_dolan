from odoo import _, fields, models
from odoo.exceptions import UserError


class AfipInvoiceDate(models.TransientModel):
    _name = 'l10n_ar.afip.invoice.date'
    _description = 'Corrección de fecha fiscal de factura argentina'

    move_id = fields.Many2one('account.move', required=True, readonly=True, ondelete='cascade')
    current_date = fields.Date(related='move_id.invoice_date', string='Fecha de factura actual')
    invoice_date = fields.Date(string='Nueva fecha de factura', required=True)

    def action_apply(self):
        self.ensure_one()
        move = self.move_id
        if (
            move.state != 'draft'
            or move.country_code != 'AR'
            or move.move_type not in ('out_invoice', 'out_refund')
            or not move.l10n_latam_document_type_id
            or move.l10n_ar_afip_auth_code
            or move.l10n_ar_caea_id
        ):
            raise UserError(_('Solo se puede corregir la fecha fiscal de un comprobante argentino en borrador sin CAE ni CAEA.'))
        move.write({'invoice_date': self.invoice_date})
        return {'type': 'ir.actions.client', 'tag': 'reload'}
