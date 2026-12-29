# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo.exceptions import UserError
from odoo.addons.l10n_it_forfettario.models.ravvedimento import fiscal_due_date
from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestDeadlineTools(ForfettarioCommon):
    """Ravvedimento, rateazione e bollo trimestrale."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Deadline = cls.env['l10n_it_forfettario.tax.deadline']

    def _deadline(self, tax_type, due, amount, **vals):
        return self.Deadline.create({
            'name': 'Scadenza di prova', 'company_id': self.company.id,
            'year': due.year - 1, 'tax_type': tax_type, 'date_due': due,
            'amount': amount, **vals})

    # --- ravvedimento ------------------------------------------------------

    def _ravvedimento(self, deadline, payment_date):
        return self.env['l10n_it_forfettario.ravvedimento'].with_context(
            default_deadline_id=deadline.id).create({'payment_date': payment_date})

    def test_ravvedimento_oltre_novanta_giorni(self):
        # Caso reale: 2.082 € del 30/11/2025 (domenica) versati il 13/10/2026
        deadline = self._deadline('imposta_acconto_2', date(2025, 11, 30), 2082.0)
        wizard = self._ravvedimento(deadline, date(2026, 10, 13))
        self.assertEqual(wizard.date_due, date(2025, 12, 1))
        self.assertEqual(wizard.days_late, 316)
        self.assertAlmostEqual(wizard.sanction_rate, 3.125, 4)
        self.assertAlmostEqual(wizard.sanction_amount, 65.06, 2)
        self.assertAlmostEqual(wizard.interest_amount, 29.52, 2)

        action = wizard.action_apply()
        created = self.Deadline.browse(action['res_id'])
        self.assertEqual(created.tax_type, 'ravvedimento')
        self.assertAlmostEqual(created.amount, 94.58, 2)
        self.assertEqual(created.date_due, date(2026, 10, 13))
        self.assertIn('1791', created.note)

    def test_ravvedimento_sprint_e_breve(self):
        deadline = self._deadline('imposta_saldo', date(2026, 6, 30), 1000.0)
        # 10 giorni: 0,0833% al giorno
        self.assertAlmostEqual(
            self._ravvedimento(deadline, date(2026, 7, 10)).sanction_amount, 8.33, 2)
        # 20 giorni: 1,25%
        self.assertAlmostEqual(
            self._ravvedimento(deadline, date(2026, 7, 20)).sanction_amount, 12.5, 2)
        # 60 giorni: 1,39%
        self.assertAlmostEqual(
            self._ravvedimento(deadline, date(2026, 8, 29)).sanction_amount, 13.89, 2)

    def test_ravvedimento_non_vale_per_inps(self):
        deadline = self._deadline('inps_saldo', date(2026, 6, 30), 1000.0)
        wizard = self._ravvedimento(deadline, date(2026, 9, 30))
        self.assertTrue(wizard.not_applicable)
        with self.assertRaises(UserError):
            wizard.action_apply()

    def test_ravvedimento_in_tempo_non_serve(self):
        deadline = self._deadline('imposta_saldo', date(2026, 6, 30), 1000.0)
        with self.assertRaises(UserError):
            self._ravvedimento(deadline, date(2026, 6, 30)).action_apply()

    # --- rateazione --------------------------------------------------------

    def _plan(self, deadlines, instalments):
        return self.env['l10n_it_forfettario.instalment.plan'].with_context(
            active_model=self.Deadline._name, active_ids=deadlines.ids,
        ).create({'instalments': instalments})

    def test_rateazione_in_tre_rate(self):
        saldo = self._deadline('imposta_saldo', date(2027, 6, 30), 600.0, auto_generated=True)
        acconto = self._deadline('imposta_acconto_1', date(2027, 6, 30), 900.0, auto_generated=True)
        wizard = self._plan(saldo | acconto, 3)
        self.assertEqual(wizard.max_instalments, 7)
        self.assertAlmostEqual(wizard.total_amount, 1500.0, 2)
        wizard.action_apply()

        rate = self.Deadline.search([
            ('company_id', '=', self.company.id), ('tax_type', '=', 'imposta_saldo'),
            ('year', '=', 2026)], order='date_due')
        self.assertEqual(rate.mapped('date_due'),
                         [date(2027, 6, 30), date(2027, 7, 16), date(2027, 8, 20)])
        self.assertEqual(rate.mapped('amount'), [200.0, 200.0, 200.0])
        self.assertFalse(any(rate.mapped('auto_generated')))

        interessi = self.Deadline.search([
            ('company_id', '=', self.company.id), ('tax_type', '=', 'interessi')],
            order='date_due')
        # 500 € a rata: 0,18% a luglio, 0,51% ad agosto
        self.assertEqual(interessi.mapped('amount'), [0.9, 2.55])

    def test_rateazione_rifiuta_troppe_rate_e_scadenze_pagate(self):
        saldo = self._deadline('imposta_saldo', date(2027, 6, 30), 600.0)
        with self.assertRaises(UserError):
            self._plan(saldo, 8).action_apply()
        saldo.action_mark_paid()
        with self.assertRaises(UserError):
            self._plan(saldo, 2).action_apply()

    def test_rateazione_solo_saldo_e_primo_acconto(self):
        secondo = self._deadline('imposta_acconto_2', date(2027, 11, 30), 600.0)
        with self.assertRaises(UserError):
            self._plan(secondo, 2).action_apply()

    # --- bollo -------------------------------------------------------------

    def test_bollo_trimestri_accorpati(self):
        self._skip_if_oca_stamp()
        self._create_invoice(100.0, invoice_date=date(self.year, 2, 1))
        self._create_invoice(100.0, invoice_date=date(self.year, 5, 1))
        self._create_invoice(100.0, invoice_date=date(self.year, 11, 5))
        # sotto 77,47 € il bollo non è dovuto
        self._create_invoice(50.0, invoice_date=date(self.year, 3, 1))

        deadlines = self.Deadline._generate_bollo(self.company, self.year)
        self.assertEqual(deadlines.mapped('tax_type'), ['bollo', 'bollo'])
        primi, quarto = deadlines.sorted('date_due')
        self.assertEqual(primi.date_due, fiscal_due_date(date(self.year, 11, 30)))
        self.assertAlmostEqual(primi.amount, 4.0, 2)
        self.assertIn('1°-3°', primi.name)
        # fine febbraio dell'anno dopo, o il primo giorno lavorativo successivo
        self.assertEqual(
            quarto.date_due, fiscal_due_date(date(self.year + 1, 3, 1) - timedelta(days=1)))
        self.assertAlmostEqual(quarto.amount, 2.0, 2)

    def test_bollo_rigenerazione_tiene_le_pagate(self):
        self._skip_if_oca_stamp()
        self._create_invoice(100.0, invoice_date=date(self.year, 2, 1))
        self._create_invoice(100.0, invoice_date=date(self.year, 11, 5))
        first = self.Deadline._generate_bollo(self.company, self.year).sorted('date_due')
        first[0].action_mark_paid()
        again = self.Deadline._generate_bollo(self.company, self.year)
        self.assertEqual(len(again), 1)
        self.assertEqual(self.Deadline.search_count([
            ('company_id', '=', self.company.id), ('tax_type', '=', 'bollo'),
            ('year', '=', self.year)]), 2)

    def test_bollo_non_tocca_lo_scadenziario_annuale(self):
        self._skip_if_oca_stamp()
        self._create_invoice(100.0, invoice_date=date(self.year, 2, 1))
        bollo = self.Deadline._generate_bollo(self.company, self.year)
        self.Deadline._generate_for_year(self.company, self.year, revenue=30000.0)
        self.assertTrue(bollo.exists())
