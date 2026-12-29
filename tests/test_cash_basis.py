# -*- coding: utf-8 -*-

from datetime import date

from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestCashBasis(ForfettarioCommon):
    """Principio di cassa: l'anno lo decide l'incasso, non la fattura."""

    def test_incasso_nello_stesso_anno(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 15))
        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year), 1000.0)

    def test_fattura_dicembre_incassata_gennaio(self):
        """Il caso che il criterio per data documento sbagliava."""
        move = self._create_invoice(1000.0, invoice_date=date(self.year - 1, 12, 20))
        self._pay(move, payment_date=date(self.year, 1, 10))

        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year), 1000.0,
            "l'incasso di gennaio è reddito dell'anno nuovo")
        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year - 1), 0.0,
            "nell'anno di emissione non è stato incassato nulla")

    def test_quota_da_fatture_di_anni_precedenti(self):
        """Lo spaccato in dashboard: quanta parte dell'incassato viene da prima."""
        old = self._create_invoice(1000.0, invoice_date=date(self.year - 1, 12, 20))
        self._pay(old, payment_date=date(self.year, 1, 10))
        new = self._create_invoice(500.0, invoice_date=date(self.year, 2, 1))
        self._pay(new, payment_date=date(self.year, 2, 5))

        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_prior_years(self.year), 1000.0)
        dashboard = self.env['l10n_it_forfettario.dashboard'].create({
            'company_id': self.company.id, 'year': self.year})
        self.assertEqual(dashboard.total_revenue, 1500.0)
        self.assertEqual(dashboard.revenue_prior_years, 1000.0)

        self.company.l10n_it_forfettario_cash_basis = 'invoice_date'
        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_prior_years(self.year), 0.0)

    def test_criterio_per_data_documento(self):
        """Cambiando criterio la stessa fattura si sposta nell'anno di emissione."""
        move = self._create_invoice(1000.0, invoice_date=date(self.year - 1, 12, 20))
        self._pay(move, payment_date=date(self.year, 1, 10))
        self.company.l10n_it_forfettario_cash_basis = 'invoice_date'

        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year - 1), 1000.0)
        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year), 0.0)

    def test_incasso_parziale_pesa_pro_quota(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, amount=400.0, payment_date=date(self.year, 4, 1))
        self.assertAlmostEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year), 400.0, 2)

    def test_fattura_non_incassata_non_conta(self):
        self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self.assertEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year), 0.0)
        self.assertEqual(
            self.company._l10n_it_forfettario_open_invoiced(self.year), 1000.0,
            "resta però fra le entrate ancora attese")

    def test_cashed_amounts_mappa_le_fatture(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 15))
        cashed = self.company._l10n_it_forfettario_cashed_amounts(self.year)
        self.assertIn(move, cashed)
        self.assertAlmostEqual(cashed[move], 1000.0, 2)

    def test_nota_di_credito_riduce_il_fatturato(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 15))
        refund = self._create_invoice(
            200.0, invoice_date=date(self.year, 5, 1), move_type='out_refund')
        self._pay(refund, payment_date=date(self.year, 5, 10))
        self.assertAlmostEqual(
            self.company._l10n_it_forfettario_cashed_revenue(self.year), 800.0, 2)
