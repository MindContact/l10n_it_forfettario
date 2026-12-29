# -*- coding: utf-8 -*-

from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestComputeTaxes(ForfettarioCommon):
    """Il motore di calcolo: è la formula da cui dipende tutto il resto."""

    def test_gestione_separata(self):
        # coefficiente 100%, INPS 10%, imposta 15% sull'imponibile netto contributi
        res = self.company._l10n_it_forfettario_compute_taxes(10000.0)
        self.assertEqual(res['taxable'], 10000.0)
        self.assertEqual(res['inps'], 1000.0)
        self.assertEqual(res['taxable_for_imposta'], 9000.0)
        self.assertEqual(res['imposta'], 1350.0)
        self.assertEqual(res['total_taxes'], 2350.0)
        self.assertEqual(res['net'], 7650.0)

    def test_coefficiente_ateco(self):
        self.company.l10n_it_forfettario_ateco_coef = 67.0
        res = self.company._l10n_it_forfettario_compute_taxes(10000.0)
        self.assertEqual(res['taxable'], 6700.0)

    def test_aliquota_startup(self):
        self.company.l10n_it_forfettario_imposta_rate = '5'
        res = self.company._l10n_it_forfettario_compute_taxes(10000.0)
        self.assertEqual(res['imposta'], 450.0)

    def test_commercianti_sotto_minimale(self):
        """Sotto il minimale si paga la sola quota fissa."""
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
            'l10n_it_forfettario_inps_rate': 24.0,
        })
        res = self.company._l10n_it_forfettario_compute_taxes(10000.0)
        self.assertEqual(res['inps_fixed'], 4000.0)
        self.assertEqual(res['inps_variable'], 0.0)

    def test_commercianti_eccedenza_minimale(self):
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
            'l10n_it_forfettario_inps_rate': 24.0,
        })
        res = self.company._l10n_it_forfettario_compute_taxes(20000.0)
        self.assertEqual(res['inps_variable'], 480.0)  # (20000 − 18000) × 24%
        self.assertEqual(res['inps'], 4480.0)

    def test_riduzione_35_su_entrambe_le_quote(self):
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
            'l10n_it_forfettario_inps_rate': 24.0,
            'l10n_it_forfettario_inps_reduction': True,
        })
        res = self.company._l10n_it_forfettario_compute_taxes(20000.0)
        self.assertEqual(res['inps_fixed'], 2600.0)
        self.assertEqual(res['inps_variable'], 312.0)

    def test_deduzione_esplicita(self):
        """inps_deductible cambia solo la deduzione, non i contributi dovuti."""
        res = self.company._l10n_it_forfettario_compute_taxes(
            10000.0, inps_deductible=0.0)
        self.assertEqual(res['inps'], 1000.0, "i contributi dovuti non cambiano")
        self.assertEqual(res['inps_deductible'], 0.0)
        self.assertEqual(res['imposta'], 1500.0, "senza deduzione l'imposta è più alta")

    def test_deduzione_negativa_ignorata(self):
        res = self.company._l10n_it_forfettario_compute_taxes(
            10000.0, inps_deductible=-500.0)
        self.assertEqual(res['inps_deductible'], 0.0)

    def test_imponibile_mai_negativo(self):
        """Contributi superiori all'imponibile non producono una base negativa."""
        self.company.l10n_it_forfettario_inps_rate = 150.0
        res = self.company._l10n_it_forfettario_compute_taxes(1000.0)
        self.assertEqual(res['taxable_for_imposta'], 0.0)
        self.assertEqual(res['imposta'], 0.0)

    def test_fatturato_nullo(self):
        res = self.company._l10n_it_forfettario_compute_taxes(0.0)
        self.assertEqual(res['total_taxes'], 0.0)
        self.assertEqual(res['net'], 0.0)

    def test_deduction_amount_segue_configurazione(self):
        self.assertIsNone(
            self.company._l10n_it_forfettario_deduction_amount(self.year),
            "col criterio per maturazione la formula usa il proprio default")
        self.company.l10n_it_forfettario_deduction_basis = 'versato'
        self.assertEqual(
            self.company._l10n_it_forfettario_deduction_amount(self.year), 0.0,
            "senza versamenti registrati non si deduce nulla")
