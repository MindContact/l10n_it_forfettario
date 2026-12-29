# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo.addons.l10n_it_forfettario.models.ravvedimento import fiscal_due_date
from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestTaxDeadline(ForfettarioCommon):
    """Scadenziario: generazione, garanzie di rigenerazione, promemoria."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Deadline = cls.env['l10n_it_forfettario.tax.deadline']

    def _generate(self, revenue=30000.0, **kwargs):
        return self.Deadline._generate_for_year(
            self.company, self.year, revenue=revenue, **kwargs)

    def _by_type(self, deadlines, tax_type):
        return deadlines.filtered(lambda d: d.tax_type == tax_type)

    # --- generazione -----------------------------------------------------

    def test_saldo_e_acconti(self):
        # 30.000 → INPS 3.000 → base 27.000 → imposta 4.050
        deadlines = self._generate()
        saldo = self._by_type(deadlines, 'imposta_saldo')
        self.assertEqual(saldo.amount, 4050.0)
        self.assertEqual(saldo.date_due, fiscal_due_date(date(self.year + 1, 6, 30)))

        primo = self._by_type(deadlines, 'imposta_acconto_1')
        secondo = self._by_type(deadlines, 'imposta_acconto_2')
        self.assertAlmostEqual(primo.amount, 2025.0, 2)   # 50%
        self.assertAlmostEqual(secondo.amount, 2025.0, 2)  # 50%
        self.assertEqual(secondo.date_due, fiscal_due_date(date(self.year + 1, 11, 30)))

    def test_acconti_quaranta_sessanta(self):
        # Stesso totale del 50/50, diviso come lo chiede il commercialista
        self.company.l10n_it_forfettario_acconto_split = '40_60'
        deadlines = self._generate()
        primo = self._by_type(deadlines, 'imposta_acconto_1')
        secondo = self._by_type(deadlines, 'imposta_acconto_2')
        self.assertAlmostEqual(primo.amount, 1620.0, 2)    # 40% di 4.050
        self.assertAlmostEqual(secondo.amount, 2430.0, 2)  # 60% di 4.050
        self.assertIn('40%', primo.name)
        self.assertIn('60%', secondo.name)

    def test_nessun_acconto_sotto_la_soglia_minima(self):
        # imposta risultante < 51,65 €
        deadlines = self._generate(revenue=300.0)
        self.assertFalse(self._by_type(deadlines, 'imposta_acconto_1'))
        self.assertFalse(self._by_type(deadlines, 'imposta_acconto_2'))

    def test_acconto_in_unica_rata(self):
        # imposta fra 51,65 e 257,52 €
        deadlines = self._generate(revenue=1200.0)
        self.assertFalse(self._by_type(deadlines, 'imposta_acconto_1'))
        unica = self._by_type(deadlines, 'imposta_acconto_2')
        self.assertEqual(len(unica), 1)
        self.assertEqual(unica.date_due, fiscal_due_date(date(self.year + 1, 11, 30)))

    def test_acconto_inps_in_due_rate(self):
        deadlines = self._generate()
        # INPS 3.000 → acconto 80% = 2.400 → due rate da 1.200
        self.assertAlmostEqual(
            self._by_type(deadlines, 'inps_acconto_1').amount, 1200.0, 2)
        self.assertAlmostEqual(
            self._by_type(deadlines, 'inps_acconto_2').amount, 1200.0, 2)

    def test_saldo_al_netto_degli_acconti(self):
        """Gli acconti generati l'anno prima si scalano dal saldo."""
        self.Deadline._generate_for_year(self.company, self.year - 1, revenue=20000.0)
        # anno prima: imposta 2.700 → acconti 1.350 + 1.350; INPS 2.000 → 800 + 800
        deadlines = self._generate()
        self.assertAlmostEqual(
            self._by_type(deadlines, 'imposta_saldo').amount, 4050.0 - 2700.0, 2)
        self.assertAlmostEqual(
            self._by_type(deadlines, 'inps_saldo').amount, 3000.0 - 1600.0, 2)

    def test_acconto_ricalcolato_riduce_meno_il_saldo(self):
        """Un acconto pagato meno del previsto lascia più saldo da versare."""
        prev = self.Deadline._generate_for_year(
            self.company, self.year - 1, revenue=20000.0)
        secondo = self._by_type(prev, 'imposta_acconto_2')
        secondo.write({'state': 'paid', 'amount_paid': 1000.0})
        deadlines = self._generate()
        self.assertAlmostEqual(
            self._by_type(deadlines, 'imposta_saldo').amount, 4050.0 - 1350.0 - 1000.0, 2)

    def test_credito_del_saldo_compensa_gli_acconti(self):
        """Acconti oltre il dovuto: niente saldo, il credito scala il primo acconto."""
        self.Deadline._generate_for_year(self.company, self.year - 1, revenue=40000.0)
        # anno prima: imposta 5.400 versata in acconto; quest'anno dovuti 4.050
        deadlines = self._generate()
        self.assertFalse(self._by_type(deadlines, 'imposta_saldo'))
        self.assertAlmostEqual(
            self._by_type(deadlines, 'imposta_acconto_1').amount, 2025.0 - 1350.0, 2)
        self.assertAlmostEqual(
            self._by_type(deadlines, 'imposta_acconto_2').amount, 2025.0, 2)

    def test_acconto_inps_commercianti_al_cento_per_cento(self):
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
        })
        # 30.000 → eccedenza 12.000 × 10% = 1.200 → due rate da 600
        deadlines = self._generate()
        self.assertAlmostEqual(
            self._by_type(deadlines, 'inps_acconto_1').amount, 600.0, 2)
        self.assertAlmostEqual(
            self._by_type(deadlines, 'inps_acconto_2').amount, 600.0, 2)

    def test_parametri_inps_per_anno(self):
        """Ogni anno si calcola con la sua quota fissa e il suo minimale."""
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
        })
        self.env['l10n_it_forfettario.inps.year'].create([{
            'company_id': self.company.id, 'year': self.year,
            'inps_rate': 10.0, 'inps_fixed': 3600.0, 'inps_minimale': 20000.0,
        }, {
            'company_id': self.company.id, 'year': self.year + 1,
            'inps_rate': 10.0, 'inps_fixed': 4000.0, 'inps_minimale': 22000.0,
        }])
        deadlines = self._generate()
        self.assertEqual(
            sum(self._by_type(deadlines, 'inps_fisso').mapped('amount')), 3600.0)
        # saldo sull'anno: (30.000 − 20.000) × 10%; acconti sul minimale dell'anno dopo
        self.assertAlmostEqual(self._by_type(deadlines, 'inps_saldo').amount, 1000.0, 2)
        self.assertAlmostEqual(
            self._by_type(deadlines, 'inps_acconto_1').amount, 400.0, 2)
        # un anno senza riga usa le impostazioni
        taxes = self.company._l10n_it_forfettario_compute_taxes(30000.0, year=self.year - 3)
        self.assertEqual(taxes['inps_fixed'], 4000.0)

    def test_quattro_rate_fisse_per_i_commercianti(self):
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
        })
        deadlines = self._generate(revenue=10000.0)
        rate = self._by_type(deadlines, 'inps_fisso')
        self.assertEqual(len(rate), 4)
        self.assertEqual(sum(rate.mapped('amount')), 4000.0)
        self.assertEqual(max(rate.mapped('date_due')), fiscal_due_date(date(self.year + 1, 2, 16)))

    def test_diritto_camerale(self):
        self.company.l10n_it_forfettario_diritto_camerale = 120.0
        deadlines = self._generate()
        camerale = self._by_type(deadlines, 'diritto_camerale')
        self.assertEqual(camerale.amount, 120.0)

    def test_fatturato_nullo_non_genera_nulla(self):
        self.assertFalse(self._generate(revenue=0.0))

    # --- metodo previsionale ---------------------------------------------

    def test_previsionale_riduce_gli_acconti(self):
        storico = self._generate()
        acconto_storico = self._by_type(storico, 'imposta_acconto_1').amount

        previsionale = self._generate(acconto_revenue=15000.0)
        acconto_previsto = self._by_type(previsionale, 'imposta_acconto_1').amount

        self.assertLess(acconto_previsto, acconto_storico)
        self.assertEqual(
            self._by_type(previsionale, 'imposta_saldo').amount, 4050.0,
            "il saldo resta ancorato al consuntivo dell'anno")

    def test_previsionale_dichiara_la_base_nelle_note(self):
        deadlines = self._generate(acconto_revenue=15000.0)
        nota = self._by_type(deadlines, 'imposta_acconto_1').note
        self.assertIn('previsionale', nota)

    def test_stessa_base_stessi_importi(self):
        """Passare la stessa base non deve cambiare nulla rispetto allo storico."""
        storico = self._generate()
        importi_storici = sorted(storico.mapped('amount'))
        pari = self._generate(acconto_revenue=30000.0)
        self.assertEqual(sorted(pari.mapped('amount')), importi_storici)

    # --- rigenerazione ----------------------------------------------------

    def test_rigenerazione_sostituisce_le_stime_aperte(self):
        self._generate()
        self._generate(revenue=60000.0)
        saldi = self.Deadline.search([
            ('company_id', '=', self.company.id),
            ('tax_type', '=', 'imposta_saldo'),
        ])
        self.assertEqual(len(saldi), 1, "la stima vecchia viene sostituita")
        self.assertEqual(saldi.amount, 8100.0)

    def test_rigenerazione_non_tocca_le_pagate(self):
        deadlines = self._generate()
        saldo = self._by_type(deadlines, 'imposta_saldo')
        saldo.action_mark_paid()
        self._generate(revenue=60000.0)
        self.assertTrue(saldo.exists())
        self.assertEqual(saldo.state, 'paid')

    def test_rigenerazione_non_raddoppia_le_pagate(self):
        """Una scadenza pagata occupa il suo posto: la stima non si ricrea."""
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
        })
        deadlines = self._generate()
        self._by_type(deadlines, 'imposta_saldo').action_mark_paid()
        rate = self._by_type(deadlines, 'inps_fisso').sorted('date_due')
        rate[:2].action_mark_paid()
        date_aperte = rate[2:].mapped('date_due')
        self._generate(revenue=60000.0)

        domain = [('company_id', '=', self.company.id), ('year', '=', self.year)]
        self.assertEqual(self.Deadline.search_count(
            domain + [('tax_type', '=', 'imposta_saldo')]), 1)
        fisse = self.Deadline.search(domain + [('tax_type', '=', 'inps_fisso')])
        self.assertEqual(len(fisse), 4)
        self.assertEqual(
            fisse.filtered(lambda d: d.state != 'paid').mapped('date_due'),
            date_aperte, "si ricreano solo le rate ancora aperte")

    def test_rigenerazione_non_tocca_le_manuali(self):
        manuale = self.Deadline.create({
            'name': 'Rata concordata col commercialista',
            'company_id': self.company.id,
            'year': self.year,
            'tax_type': 'other',
            'date_due': date(self.year + 1, 6, 30),
            'amount': 500.0,
        })
        self._generate()
        self.assertTrue(manuale.exists())

    def test_rigenerazione_non_tocca_le_annullate(self):
        deadlines = self._generate()
        saldo = self._by_type(deadlines, 'imposta_saldo')
        saldo.action_cancel()
        self._generate()
        self.assertTrue(saldo.exists())

    # --- stato e importi --------------------------------------------------

    def test_residuo_e_versamento_parziale(self):
        deadline = self._by_type(self._generate(), 'imposta_saldo')
        deadline.amount_paid = 50.0
        self.assertEqual(deadline.amount_residual, deadline.amount - 50.0)

    def test_residuo_mai_negativo(self):
        deadline = self._by_type(self._generate(), 'imposta_saldo')
        deadline.amount_paid = deadline.amount + 100.0
        self.assertEqual(deadline.amount_residual, 0.0)

    def test_segna_come_pagata(self):
        deadline = self._by_type(self._generate(), 'imposta_saldo')
        deadline.action_mark_paid()
        self.assertEqual(deadline.state, 'paid')
        self.assertEqual(deadline.amount_paid, deadline.amount)
        self.assertTrue(deadline.payment_date)

    def test_scaduta_e_ricercabile(self):
        deadline = self.Deadline.create({
            'name': 'Scaduta',
            'company_id': self.company.id,
            'year': self.year,
            'tax_type': 'other',
            'date_due': date.today() - timedelta(days=5),
            'amount': 100.0,
        })
        self.assertTrue(deadline.is_overdue)
        self.assertIn(deadline, self.Deadline.search([('is_overdue', '=', True)]))

        deadline.action_mark_paid()
        self.assertFalse(deadline.is_overdue, "una scadenza pagata non è scaduta")

    # --- promemoria --------------------------------------------------------

    def _deadline_in_days(self, days):
        return self.Deadline.create({
            'name': 'Scadenza con promemoria',
            'company_id': self.company.id,
            'year': self.year,
            'tax_type': 'other',
            'date_due': date.today() + timedelta(days=days),
            'amount': 100.0,
            'user_id': self.env.user.id,
        })

    def test_promemoria_creato_una_sola_volta(self):
        deadline = self._deadline_in_days(15)
        self.Deadline._cron_deadline_reminder()
        self.assertEqual(len(deadline.activity_ids), 1)

        self.Deadline._cron_deadline_reminder()
        self.assertEqual(
            len(deadline.activity_ids), 1,
            "il cron eseguito due volte non deve duplicare l'attività")

    def test_nessun_promemoria_troppo_presto(self):
        deadline = self._deadline_in_days(90)
        self.Deadline._cron_deadline_reminder()
        self.assertFalse(deadline.activity_ids)

    def test_promemoria_di_ritardo(self):
        deadline = self._deadline_in_days(-3)
        self.Deadline._cron_deadline_reminder()
        self.assertEqual(len(deadline.activity_ids), 1)
        self.assertTrue(deadline.reminder_overdue_sent)

    def test_spostare_la_scadenza_riazzera_i_flag(self):
        deadline = self._deadline_in_days(15)
        self.Deadline._cron_deadline_reminder()
        self.assertTrue(deadline.reminder_first_sent)

        deadline.date_due = date.today() + timedelta(days=40)
        self.assertFalse(
            deadline.reminder_first_sent,
            "sulla nuova data il ciclo di avvisi deve ripartire")

    def test_preavviso_disattivabile(self):
        self.company.write({
            'l10n_it_forfettario_reminder_days_first': 0,
            'l10n_it_forfettario_reminder_days_second': 0,
        })
        deadline = self._deadline_in_days(3)
        self.Deadline._cron_deadline_reminder()
        self.assertFalse(deadline.activity_ids)
