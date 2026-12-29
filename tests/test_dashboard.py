# -*- coding: utf-8 -*-

from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestDashboard(ForfettarioCommon):
    """Dashboard, simulatore, requisiti e accantonamento."""

    def _dashboard(self, **vals):
        return self.env['l10n_it_forfettario.dashboard'].create({
            'company_id': self.company.id,
            'year': self.year,
            **vals,
        })

    # --- indicatori --------------------------------------------------------

    def test_consuntivo_sul_solo_incassato(self):
        move = self._create_invoice(10000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 10))
        self._create_invoice(5000.0, invoice_date=date(self.year, 4, 1))

        dash = self._dashboard()
        self.assertAlmostEqual(dash.total_revenue, 10000.0, 2)
        self.assertAlmostEqual(dash.estimated_inps, 1000.0, 2)
        self.assertAlmostEqual(dash.estimated_imposta, 1350.0, 2)
        self.assertAlmostEqual(dash.salvadanaio_amount, 2350.0, 2)
        self.assertAlmostEqual(dash.revenue_invoiced_open, 5000.0, 2)

    def test_base_previsionale_alza_le_stime(self):
        move = self._create_invoice(10000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 10))
        self._create_invoice(5000.0, invoice_date=date(self.year, 4, 1))

        solo_cassa = self._dashboard(forecast_basis='cashed')
        previsione = self._dashboard(forecast_basis='forecast')
        self.assertGreater(previsione.salvadanaio_forecast,
                           solo_cassa.salvadanaio_forecast)

    def test_allarme_soglia(self):
        move = self._create_invoice(90000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 10))
        dash = self._dashboard()
        self.assertTrue(dash.threshold_alert)
        self.assertEqual(dash.threshold_progress, 100.0)

    def test_copertura_su_liquidita_generale(self):
        self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 1000.0,
        })
        dash = self._dashboard()
        self.assertAlmostEqual(dash.deadline_open, 1000.0, 2)
        self.assertFalse(dash.salvadanaio_journal_set)

    def test_copertura_sul_conto_dedicato(self):
        """Col conto dedicato la copertura ignora il resto della liquidità."""
        self.company.l10n_it_forfettario_salvadanaio_journal_id = \
            self.company_data['default_journal_bank']
        self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 1000.0,
        })
        dash = self._dashboard()
        self.assertTrue(dash.salvadanaio_journal_set)
        self.assertEqual(dash.salvadanaio_journal_id,
                         self.company_data['default_journal_bank'],
                         "la pagina deve dire quale conto è il salvadanaio")
        # la pagina lavora su un record non salvato: il conto deve esserci anche lì
        unsaved = self.env['l10n_it_forfettario.dashboard'].new({
            'company_id': self.company.id, 'year': self.year})
        self.assertEqual(unsaved.salvadanaio_journal_id,
                         self.company_data['default_journal_bank'])
        self.assertAlmostEqual(
            dash.salvadanaio_gap, 1000.0 - dash.salvadanaio_balance, 2)

    def test_contributi_versati_esposti_sempre(self):
        move = self._create_invoice(10000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 10))
        dash = self._dashboard()
        self.assertEqual(dash.inps_paid_year, 0.0)
        self.assertAlmostEqual(dash.imposta_versato, 1500.0, 2)
        self.assertAlmostEqual(dash.imposta_deduction_delta, 150.0, 2,
                               "senza versamenti l'imposta per cassa è più alta")

    def test_contributi_versati_dopo_un_pagamento(self):
        self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo INPS', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'inps_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 800.0, 'amount_paid': 800.0, 'state': 'paid',
            'payment_date': date(self.year, 6, 30),
        })
        self.assertEqual(
            self.company._l10n_it_forfettario_inps_paid(self.year), 800.0)

    # --- azioni -------------------------------------------------------------

    def test_genera_scadenze_dalla_dashboard(self):
        move = self._create_invoice(30000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 10))
        dash = self._dashboard(forecast_basis='cashed')
        dash.action_generate_deadlines()
        deadlines = self.env['l10n_it_forfettario.tax.deadline'].search([
            ('company_id', '=', self.company.id),
        ])
        self.assertTrue(deadlines)

    def test_accantonamento_senza_conto_dedicato(self):
        dash = self._dashboard()
        with self.assertRaises(UserError):
            dash.action_set_aside()

    def test_giroconto_di_accantonamento(self):
        wizard = self.env['l10n_it_forfettario.set.aside'].create({
            'company_id': self.company.id,
            'amount': 500.0,
            'date': date(self.year, 6, 1),
            'journal_source_id': self.company_data['default_journal_bank'].id,
            'journal_dest_id': self.company_data['default_journal_cash'].id,
        })
        action = wizard.action_create_move()
        move = self.env['account.move'].browse(action['res_id'])
        self.assertEqual(move.state, 'draft', "il giroconto va confermato a mano")
        self.assertEqual(len(move.line_ids), 2)
        self.assertAlmostEqual(sum(move.line_ids.mapped('debit')), 500.0, 2)
        self.assertAlmostEqual(sum(move.line_ids.mapped('credit')), 500.0, 2)

    def test_giroconto_su_stesso_conto_rifiutato(self):
        journal = self.company_data['default_journal_bank']
        wizard = self.env['l10n_it_forfettario.set.aside'].create({
            'company_id': self.company.id,
            'amount': 500.0,
            'journal_source_id': journal.id,
            'journal_dest_id': journal.id,
        })
        with self.assertRaises(UserError):
            wizard.action_create_move()

    # --- simulatore ---------------------------------------------------------

    def test_simulatore_a_zero_coincide_col_consuntivo(self):
        move = self._create_invoice(10000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 10))
        dash = self._dashboard(forecast_basis='cashed')
        sim = self.env['l10n_it_forfettario.simulator'].create({
            'company_id': self.company.id,
            'year': self.year,
            'base_type': 'cashed',
            'extra_revenue': 0.0,
        })
        self.assertAlmostEqual(sim.simulated_taxes, dash.salvadanaio_amount, 2)
        self.assertAlmostEqual(sim.delta_taxes, 0.0, 2)

    def test_simulatore_con_incasso_extra(self):
        sim = self.env['l10n_it_forfettario.simulator'].create({
            'company_id': self.company.id,
            'year': self.year,
            'base_type': 'cashed',
            'extra_revenue': 10000.0,
        })
        self.assertAlmostEqual(sim.delta_taxes, 2350.0, 2)
        self.assertGreater(sim.effective_rate, 0.0)
        self.assertAlmostEqual(sim.threshold_left, 75000.0, 2)

    # --- requisiti ------------------------------------------------------------

    def test_requisiti_entro_i_limiti(self):
        requirement = self.env['l10n_it_forfettario.requirements'].create({
            'company_id': self.company.id,
            'year': self.year,
            'employee_income': 10000.0,
            'staff_costs': 5000.0,
        })
        self.assertFalse(requirement.has_alert)

    def test_requisito_redditi_superato(self):
        requirement = self.env['l10n_it_forfettario.requirements'].create({
            'company_id': self.company.id,
            'year': self.year,
            'employee_income': 35000.0,
        })
        self.assertTrue(requirement.employee_income_alert)
        self.assertTrue(requirement.has_alert)

    def test_rapporto_cessato_disapplica_il_limite(self):
        requirement = self.env['l10n_it_forfettario.requirements'].create({
            'company_id': self.company.id,
            'year': self.year,
            'employee_income': 35000.0,
            'employee_income_ceased': True,
        })
        self.assertFalse(requirement.employee_income_alert)

    def test_requisito_spese_personale_superato(self):
        requirement = self.env['l10n_it_forfettario.requirements'].create({
            'company_id': self.company.id,
            'year': self.year,
            'staff_costs': 25000.0,
        })
        self.assertTrue(requirement.staff_costs_alert)

    def test_una_sola_scheda_per_anno(self):
        """Il vincolo di unicità impedisce due schede per lo stesso anno.

        Deve restare l'ultima operazione del test: l'IntegrityError invalida
        la transazione corrente.
        """
        self.env['l10n_it_forfettario.requirements'].create({
            'company_id': self.company.id, 'year': self.year,
        })
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self.env['l10n_it_forfettario.requirements'].create({
                'company_id': self.company.id, 'year': self.year,
            })
            self.env.flush_all()

    # --- aliquota agevolata ----------------------------------------------------

    def test_ultimo_anno_al_5_percento(self):
        self.company.write({
            'l10n_it_forfettario_imposta_rate': '5',
            'l10n_it_forfettario_data_inizio_attivita': date(self.year - 4, 1, 1),
        })
        info = self.company._l10n_it_forfettario_startup_info(self.year)
        self.assertEqual(info['last_year'], self.year)
        self.assertTrue(info['is_last_year'])
        self.assertFalse(info['expired'])

    def test_agevolazione_scaduta_con_aliquota_non_aggiornata(self):
        self.company.write({
            'l10n_it_forfettario_imposta_rate': '5',
            'l10n_it_forfettario_data_inizio_attivita': date(self.year - 8, 1, 1),
        })
        info = self.company._l10n_it_forfettario_startup_info(self.year)
        self.assertTrue(info['expired'])

    def test_senza_data_inizio_nessun_avviso(self):
        info = self.company._l10n_it_forfettario_startup_info(self.year)
        self.assertFalse(info['is_last_year'])
        self.assertFalse(info['expired'])

    # --- guida integrata -----------------------------------------------------

    def test_guida_segue_la_configurazione(self):
        self.company.l10n_it_forfettario_bollo_charge = False
        guide = self.env['l10n_it_forfettario.guide'].create({
            'company_id': self.company.id,
        })
        self.assertTrue(guide.is_forfettario)
        self.assertFalse(guide.bollo_charge)
        self.assertEqual(guide.inps_type, 'gestione_separata')
        self.assertEqual(guide.display_name, 'Guida')

    def test_guida_apre_le_schermate(self):
        guide = self.env['l10n_it_forfettario.guide'].create({})
        self.assertEqual(
            guide.action_new_invoice()['context']['default_move_type'], 'out_invoice')
        self.assertEqual(
            guide.action_open_settings()['res_model'], 'res.config.settings')
        # La vista cita le action del modulo: deve caricarsi senza riferimenti rotti.
        arch = guide.get_view(view_type='form')['arch']
        self.assertIn('action_new_invoice', arch)
        menu = self.env.ref('l10n_it_forfettario.menu_l10n_it_forfettario_guide')
        self.assertEqual(menu.action.res_model, 'l10n_it_forfettario.guide')

    def test_conto_salvadanaio_impostato_dalla_dashboard(self):
        """Il conto si sceglie dal Salvadanaio, con i soldi già presenti in bozza."""
        bank = self.company_data['default_journal_bank']
        salvadanaio = self.env['account.journal'].create({
            'name': 'Salvadanaio tasse', 'type': 'bank', 'code': 'SALV',
            'company_id': self.company.id,
        })
        dash = self._dashboard()
        action = dash.action_setup_salvadanaio()
        wizard = self.env[action['res_model']].with_context(**action['context']).create({
            'journal_id': salvadanaio.id,
            'opening_amount': 250.0,
            'source_journal_id': bank.id,
        })
        result = wizard.action_apply()
        self.assertEqual(self.company.l10n_it_forfettario_salvadanaio_journal_id, salvadanaio)
        move = self.env['account.move'].browse(result['res_id'])
        self.assertEqual(move.state, 'draft', "è denaro vero: lo conferma l'utente")
        move.action_post()
        self.assertAlmostEqual(self._dashboard().salvadanaio_balance, 250.0, 2)

    def test_conto_salvadanaio_senza_saldo_iniziale(self):
        salvadanaio = self.env['account.journal'].create({
            'name': 'Salvadanaio tasse', 'type': 'bank', 'code': 'SALV',
            'company_id': self.company.id,
        })
        wizard = self.env['l10n_it_forfettario.salvadanaio.setup'].create({
            'company_id': self.company.id, 'journal_id': salvadanaio.id})
        self.assertEqual(wizard.action_apply()['type'], 'ir.actions.act_window_close')
        self.assertTrue(self._dashboard().salvadanaio_journal_set)

