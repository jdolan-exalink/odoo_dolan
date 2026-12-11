from odoo import _, api, models
from odoo.exceptions import UserError


FISCAL_MOVE_FIELDS = frozenset({
    'state', 'name', 'move_type', 'company_id', 'journal_id', 'partner_id', 'partner_shipping_id',
    'date', 'invoice_date', 'invoice_date_due', 'currency_id', 'invoice_currency_rate',
    'fiscal_position_id', 'invoice_payment_term_id', 'invoice_cash_rounding_id',
    'invoice_incoterm_id', 'incoterm_location', 'invoice_origin', 'ref', 'narration',
    'amount_untaxed', 'amount_tax', 'amount_total', 'tax_totals', 'line_ids', 'invoice_line_ids',
    'l10n_latam_document_type_id', 'l10n_latam_document_number',
    'l10n_ar_afip_auth_mode', 'l10n_ar_afip_auth_code', 'l10n_ar_afip_auth_code_due',
    'l10n_ar_fiscal_auth_code', 'l10n_ar_fiscal_auth_code_due', 'l10n_ar_caea_id',
    'l10n_ar_caea_generated_at', 'l10n_ar_afip_concept', 'l10n_ar_afip_service_start',
    'l10n_ar_afip_service_end', 'l10n_ar_afip_responsibility_type_id', 'l10n_ar_fce_cbu_id',
    'l10n_ar_afip_asoc_period_start', 'l10n_ar_afip_asoc_period_end',
    'l10n_ar_payment_in_same_currency', 'l10n_ar_export_permit_existing',
    'l10n_ar_export_permit_number', 'l10n_ar_export_permit_country_id',
    'l10n_ar_export_language', 'l10n_ar_export_commercial_notes', 'debit_origin_id', 'reversed_entry_id',
})

FISCAL_LINE_FIELDS = frozenset({
    'move_id', 'sequence', 'display_type', 'name', 'product_id', 'product_uom_id', 'quantity',
    'price_unit', 'discount', 'price_subtotal', 'price_total', 'tax_ids', 'tax_line_id',
    'tax_repartition_line_id', 'tax_tag_ids', 'tax_base_amount', 'currency_id', 'amount_currency',
    'balance', 'debit', 'credit', 'account_id', 'partner_id', 'date', 'date_maturity',
})


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _l10n_ar_authorized_documents(self):
        has_legacy_field = 'l10n_ar_fiscal_auth_code' in self._fields
        return self.filtered(lambda move: (
            move.country_code == 'AR'
            and move.move_type in ('out_invoice', 'out_refund', 'out_receipt')
            and (
                move.l10n_ar_afip_auth_code
                or (has_legacy_field and move.state != 'draft' and move.l10n_ar_fiscal_auth_code)
            )
        ))

    def _l10n_ar_raise_authorized_document_lock(self):
        if self:
            raise UserError(_(
                'ARCA ya autorizó %(documents)s. Los datos fiscales están bloqueados. '
                'Para corregir el comprobante, emití la nota de crédito o débito que corresponda.',
                documents=', '.join(self.mapped('display_name')),
            ))

    @api.depends('l10n_ar_afip_auth_code')
    def _compute_show_reset_to_draft_button(self):
        super()._compute_show_reset_to_draft_button()
        self._l10n_ar_authorized_documents().show_reset_to_draft_button = False

    def button_draft(self):
        self._l10n_ar_authorized_documents()._l10n_ar_raise_authorized_document_lock()
        return super().button_draft()

    def button_cancel(self):
        self._l10n_ar_authorized_documents()._l10n_ar_raise_authorized_document_lock()
        return super().button_cancel()

    def write(self, vals):
        protected = FISCAL_MOVE_FIELDS.intersection(vals)
        if protected:
            changed = self._l10n_ar_authorized_documents().filtered(
                lambda move: self._field_will_change_list(move, vals, protected)
            )
            changed._l10n_ar_raise_authorized_document_lock()
        return super().write(vals)

    def unlink(self):
        self._l10n_ar_authorized_documents()._l10n_ar_raise_authorized_document_lock()
        return super().unlink()


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.move_id._l10n_ar_authorized_documents()._l10n_ar_raise_authorized_document_lock()
        return lines

    def write(self, vals):
        protected = FISCAL_LINE_FIELDS.intersection(vals)
        if protected:
            Move = self.env['account.move']
            authorized = self.move_id._l10n_ar_authorized_documents()
            changed = self.filtered(lambda line: (
                line.move_id in authorized and Move._field_will_change_list(line, vals, protected)
            ))
            moves = changed.move_id
            if vals.get('move_id'):
                moves |= Move.browse(vals['move_id'])._l10n_ar_authorized_documents()
            moves._l10n_ar_raise_authorized_document_lock()
        return super().write(vals)

    def unlink(self):
        self.move_id._l10n_ar_authorized_documents()._l10n_ar_raise_authorized_document_lock()
        return super().unlink()
