# -*- coding: utf-8 -*-

from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestExpectedRevenue(ForfettarioCommon):
    """Lavori da fatturare: ponderazione, anno di cassa, passaggio a fattura."""

    def _expected(self, amount=1000.0, probability=100.0, payment_date=None,
                  partner=None):
        return self.env['l10n_it_forfettario.expected.revenue'].create({
            'name': 'Sviluppo modulo',
            'company_id': self.company.id,
            'partner_id': (partner or self.partner_a).id,
            'amount': amount,
            'probability': probability,
            'date_expected_invoice': date(self.year, 6, 1),
            'date_expected_payment': payment_date or date(self.year, 7, 1),
        })

    def test_importo_ponderato(self):
        record = self._expected(amount=1000.0, probability=60.0)
        self.assertEqual(record.amount_weighted, 600.0)

    def test_anno_dalla_data_di_incasso(self):
        """L'anno d'imposta lo decide l'incasso, non la fatturazione."""
        record = self._expected(payment_date=date(self.year + 1, 2, 1))
        self.assertEqual(record.year, self.year + 1)

    def test_probabilita_fuori_scala(self):
        with self.assertRaises(ValidationError):
            self._expected(probability=150.0)

    def test_crea_fattura_e_chiude_il_lavoro(self):
        record = self._expected()
        record.action_create_invoice()
        self.assertEqual(record.state, 'invoiced')
        self.assertTrue(record.invoice_id)
        self.assertEqual(record.invoice_id.move_type, 'out_invoice')
        self.assertEqual(record.invoice_id.state, 'draft',
                         "la fattura nasce in bozza, la conferma l'utente")

    def test_niente_doppia_fattura(self):
        record = self._expected()
        record.action_create_invoice()
        with self.assertRaises(UserError):
            record.action_create_invoice()

    def test_fattura_senza_cliente_rifiutata(self):
        record = self._expected()
        record.partner_id = False
        with self.assertRaises(UserError):
            record.action_create_invoice()

    def test_esce_dalle_previsioni_una_volta_fatturato(self):
        record = self._expected()
        forecast = self.company._l10n_it_forfettario_forecast_revenue(self.year)
        self.assertEqual(forecast['unbilled_weighted'], 1000.0)

        record.action_create_invoice()
        forecast = self.company._l10n_it_forfettario_forecast_revenue(self.year)
        self.assertEqual(forecast['unbilled_weighted'], 0.0,
                         "fatturato una volta, non va contato due")

    def test_annullato_esce_dalle_previsioni(self):
        record = self._expected()
        record.action_cancel()
        forecast = self.company._l10n_it_forfettario_forecast_revenue(self.year)
        self.assertEqual(forecast['unbilled_weighted'], 0.0)

    def test_composizione_delle_entrate_previste(self):
        self._expected(amount=1000.0, probability=50.0)
        move = self._create_invoice(2000.0, invoice_date=date(self.year, 5, 1))
        self._pay(move, amount=500.0, payment_date=date(self.year, 5, 20))

        forecast = self.company._l10n_it_forfettario_forecast_revenue(self.year)
        self.assertAlmostEqual(forecast['cashed'], 500.0, 2)
        self.assertAlmostEqual(forecast['invoiced_open'], 1500.0, 2)
        self.assertEqual(forecast['unbilled'], 1000.0)
        self.assertEqual(forecast['unbilled_weighted'], 500.0)
        self.assertAlmostEqual(forecast['total'], 2500.0, 2,
                               "il totale usa il ponderato, non il nominale")
