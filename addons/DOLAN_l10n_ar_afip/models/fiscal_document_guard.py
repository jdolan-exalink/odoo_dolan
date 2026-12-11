from odoo import _, api, models


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def _create_payments(self):
        self.line_ids.move_id._l10n_ar_check_payment_authorization()
        return super()._create_payments()


class AccountPartialReconcile(models.Model):
    _inherit = 'account.partial.reconcile'

    @api.model_create_multi
    def create(self, vals_list):
        line_ids = {
            vals[field]
            for vals in vals_list
            for field in ('debit_move_id', 'credit_move_id')
            if vals.get(field)
        }
        receivables = self.env['account.move.line'].browse(sorted(line_ids)).filtered(
            lambda line: line.account_type == 'asset_receivable'
        )
        receivables.move_id._l10n_ar_check_payment_authorization()
        return super().create(vals_list)


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    @api.model_create_multi
    def create(self, vals_list):
        transactions = super().create(vals_list)
        transactions.invoice_ids._l10n_ar_check_payment_authorization()
        return transactions


class AccountMoveSend(models.AbstractModel):
    _inherit = 'account.move.send'

    @api.model
    def _get_alerts(self, moves, moves_data):
        alerts = super()._get_alerts(moves, moves_data)
        pending = moves._l10n_ar_missing_electronic_authorization()
        if pending:
            alerts['l10n_ar_missing_electronic_authorization'] = {
                'level': 'warning',
                'message': _(
                    'Estos comprobantes todavía no tienen CAE ni CAEA: %(invoices)s. '
                    'Verificá su autorización antes de enviarlos.',
                    invoices=', '.join(pending.mapped('display_name')),
                ),
            }
        return alerts
