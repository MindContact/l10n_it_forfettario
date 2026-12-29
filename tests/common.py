# -*- coding: utf-8 -*-

from datetime import date

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class ForfettarioCommon(AccountTestInvoicingCommon):
    """Base dei test: una società in regime forfettario con parametri noti.

    I valori sono scelti perché i conti tornino a mente:
    coefficiente 100% e aliquota 15% rendono immediato ogni assert.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.company = cls.company_data['company']
        cls.company.write({
            'l10n_it_is_forfettario': True,
            'l10n_it_forfettario_ateco_coef': 100.0,
            'l10n_it_forfettario_imposta_rate': '15',
            'l10n_it_forfettario_inps_type': 'gestione_separata',
            'l10n_it_forfettario_inps_rate': 10.0,
            'l10n_it_forfettario_rivalsa_inps': False,
            'l10n_it_forfettario_reverse_charge': False,
            'l10n_it_forfettario_cash_basis': 'payment',
            'l10n_it_forfettario_deduction_basis': 'maturato',
        })

        cls.year = date.today().year
        # Con il modulo OCA del bollo installato l'automatismo del bollo è suo
        cls.oca_stamp = cls.env['account.move']._forfettario_oca_stamp()
        cls.bollo_product = cls.env.ref(
            'l10n_it_forfettario.product_product_marca_da_bollo')
        cls.rivalsa_product = cls.env.ref(
            'l10n_it_forfettario.product_product_rivalsa_inps')

        cls.country_de = cls.env.ref('base.de')
        cls.country_us = cls.env.ref('base.us')
        cls.partner_eu = cls.env['res.partner'].create({
            'name': 'Fornitore Berlino',
            'country_id': cls.country_de.id,
        })
        cls.partner_extra = cls.env['res.partner'].create({
            'name': 'Fornitore Seattle',
            'country_id': cls.country_us.id,
        })

    # ------------------------------------------------------------------
    # Helper condivisi
    # ------------------------------------------------------------------

    def _skip_if_oca_stamp(self):
        """Salta i test sull'automatismo del bollo quando lo gestisce OCA."""
        if self.oca_stamp:
            self.skipTest("bollo gestito dal modulo OCA l10n_it_account_stamp")

    @classmethod
    def _create_invoice(cls, amount, invoice_date=None, move_type='out_invoice',
                        partner=None, post=True):
        """Fattura con una sola riga senza imposte, creata senza onchange."""
        move = cls.env['account.move'].create({
            'move_type': move_type,
            'partner_id': (partner or cls.partner_a).id,
            'company_id': cls.company.id,
            'invoice_date': invoice_date or date(cls.year, 6, 1),
            'invoice_line_ids': [(0, 0, {
                'name': 'Prestazione',
                'quantity': 1.0,
                'price_unit': amount,
                'tax_ids': [(5, 0, 0)],
            })],
        })
        if post:
            move.action_post()
        return move

    def _pay(self, move, amount=None, payment_date=None):
        """Registra un incasso e lo riconcilia con la fattura."""
        wizard = self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=move.ids,
        ).create({
            'payment_date': payment_date or move.invoice_date,
            **({'amount': amount} if amount is not None else {}),
        })
        return wizard._create_payments()
