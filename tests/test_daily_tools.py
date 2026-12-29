# -*- coding: utf-8 -*-

import base64
import io
from datetime import date, datetime, timedelta

from odoo.addons.l10n_it_forfettario.models.ravvedimento import (
    fiscal_due_date, legal_interest)
from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestDailyTools(ForfettarioCommon):
    """Date dei versamenti, controlli di configurazione, conto delle tasse,
    promemoria di accantonamento e importazione dei movimenti bancari."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Deadline = cls.env['l10n_it_forfettario.tax.deadline']
        cls.bank = cls.company_data['default_journal_bank']
        cls.salvadanaio = cls.env['account.journal'].create({
            'name': 'Salvadanaio test', 'type': 'bank', 'code': 'SALV',
            'company_id': cls.company.id,
        })
        cls.tax_account = cls.company_data['default_account_expense']

    def _deadline(self, amount=1000.0, due=None, **vals):
        return self.Deadline.create({
            'name': 'Saldo imposta', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': due or date(self.year, 6, 30),
            'amount': amount, **vals,
        })

    def _fund(self, journal, amount):
        """Mette soldi su un conto con una registrazione manuale."""
        move = self.env['account.move'].create({
            'move_type': 'entry', 'journal_id': journal.id, 'date': date(self.year, 1, 2),
            'line_ids': [
                (0, 0, {'name': 'apertura', 'account_id': journal.default_account_id.id,
                        'debit': amount, 'credit': 0.0}),
                (0, 0, {'name': 'apertura',
                        'account_id': self.company_data['default_account_revenue'].id,
                        'debit': 0.0, 'credit': amount}),
            ],
        })
        move.action_post()
        return move

    def _balance(self, journal):
        return self.company._l10n_it_forfettario_journal_balance(journal)

    # --- date dei versamenti -----------------------------------------------

    def test_scadenza_festiva_slitta(self):
        # domenica 16 maggio 2027 → lunedì 17
        self.assertEqual(fiscal_due_date(date(2027, 5, 16)), date(2027, 5, 17))
        # festa nazionale di domenica (1° novembre 2026) → lunedì 2
        self.assertEqual(fiscal_due_date(date(2026, 11, 1)), date(2026, 11, 2))
        # Natale di venerdì, poi Santo Stefano e domenica → lunedì 28
        self.assertEqual(fiscal_due_date(date(2026, 12, 25)), date(2026, 12, 28))
        # lunedì dell'Angelo 2027 (29 marzo) → martedì 30
        self.assertEqual(fiscal_due_date(date(2027, 3, 29)), date(2027, 3, 30))
        # un giorno lavorativo resta dov'è
        self.assertEqual(fiscal_due_date(date(2027, 6, 30)), date(2027, 6, 30))

    def test_versamenti_di_agosto_al_venti(self):
        self.assertEqual(fiscal_due_date(date(2027, 8, 16)), date(2027, 8, 20))
        # il 20 agosto 2028 è domenica
        self.assertEqual(fiscal_due_date(date(2028, 8, 16)), date(2028, 8, 21))

    def test_scadenze_generate_in_giorni_lavorativi(self):
        vals = self.Deadline._prepare_deadline_vals(
            self.company, 2027, 'inps_fisso', date(2027, 5, 16), 100.0, 'Rata')
        self.assertEqual(vals['date_due'], date(2027, 5, 17))

    # --- tasso legale ------------------------------------------------------

    def test_tasso_legale_da_tabella(self):
        Interest = self.env['l10n_it_forfettario.legal.interest']
        self.assertEqual(Interest._rates()[2023], 5.0)
        Interest.create({'year': 2041, 'rate': 10.0})
        rates = Interest._rates()
        self.assertAlmostEqual(
            legal_interest(1000.0, date(2040, 12, 31), date(2041, 12, 31), rates=rates),
            100.0, 2)
        # un anno senza riga usa l'ultimo tasso noto prima di quello
        self.assertAlmostEqual(
            legal_interest(1000.0, date(2041, 12, 31), date(2042, 12, 31), rates=rates),
            100.0, 2)

    # --- controlli di configurazione ---------------------------------------

    def test_avvisi_di_configurazione(self):
        self.company.l10n_it_tax_system = 'RF19'
        base = self.company._l10n_it_forfettario_config_issues(self.year)
        self.assertFalse([i for i in base if 'ATECO' in i or 'RF19' in i or 'INPS' in i])

        self.company.write({
            'l10n_it_forfettario_ateco_coef': 0.0,
            'l10n_it_forfettario_inps_rate': 0.0,
            'l10n_it_tax_system': 'RF01',
        })
        issues = "\n".join(self.company._l10n_it_forfettario_config_issues(self.year))
        self.assertIn('ATECO', issues)
        self.assertIn('Aliquota INPS', issues)
        self.assertIn('RF19', issues)
        dash = self.env['l10n_it_forfettario.dashboard'].create({
            'company_id': self.company.id, 'year': self.year})
        self.assertIn('ATECO', dash.config_issues)

    def test_avviso_tasso_legale_mancante(self):
        current = date.today().year
        Interest = self.env['l10n_it_forfettario.legal.interest']
        Interest.search([('year', '>=', current)]).unlink()
        if current in Interest._rates():
            self.skipTest("tasso dell'anno corrente già nei valori di partenza")
        issues = "\n".join(self.company._l10n_it_forfettario_config_issues(current))
        self.assertIn('interesse legale', issues)
        Interest.create({'year': current, 'rate': 1.0})
        issues = "\n".join(self.company._l10n_it_forfettario_config_issues(current))
        self.assertNotIn('interesse legale', issues)

    # --- protezione dei dati -----------------------------------------------

    def test_scadenza_pagata_non_si_elimina(self):
        paid = self._deadline()
        paid.action_mark_paid()
        with self.assertRaises(UserError):
            paid.unlink()
        self._deadline().unlink()

    def test_ogni_azienda_vede_le_sue_scadenze(self):
        other = self.setup_other_company()['company']
        mine = self._deadline()
        theirs = self.Deadline.create({
            'name': 'Altra azienda', 'company_id': other.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30), 'amount': 5.0,
        })
        visible = self.Deadline.with_user(self.env.user).with_context(
            allowed_company_ids=self.company.ids).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(theirs, visible)

    # --- F24 pagato dal conto delle tasse ----------------------------------

    def test_versamento_registrato_sul_conto(self):
        self._fund(self.salvadanaio, 1500.0)
        deadline = self._deadline(1000.0)
        wizard = self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id, 'amount': 1000.0,
            'payment_date': date(self.year, 6, 30), 'payment_ref': 'F24 giugno',
            'register_move': True, 'journal_id': self.salvadanaio.id,
            'account_id': self.tax_account.id,
        })
        wizard.action_apply()

        self.assertEqual(deadline.state, 'paid')
        self.assertEqual(deadline.move_id.state, 'posted')
        self.assertAlmostEqual(self._balance(self.salvadanaio), 500.0, 2)
        self.assertEqual(self.company.l10n_it_forfettario_tax_account_id, self.tax_account,
                         "il conto scelto va riproposto al prossimo versamento")

    def test_versamento_sul_conto_richiede_la_contropartita(self):
        deadline = self._deadline(1000.0)
        wizard = self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id, 'amount': 1000.0,
            'payment_date': date(self.year, 6, 30),
            'register_move': True, 'journal_id': self.salvadanaio.id,
        })
        with self.assertRaises(UserError):
            wizard.action_apply()
        self.assertEqual(deadline.state, 'confirmed')

    def test_versamento_senza_registrazione(self):
        deadline = self._deadline(1000.0)
        self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id, 'amount': 1000.0,
            'payment_date': date(self.year, 6, 30), 'register_move': False,
        }).action_apply()
        self.assertEqual(deadline.state, 'paid')
        self.assertFalse(deadline.move_id)

    # --- calendario dei versamenti -----------------------------------------

    def test_calendario_versamenti(self):
        year = self.year + 1
        self._deadline(600.0, due=date(year, 3, 16))
        self._deadline(900.0, due=date(year, 6, 30))
        dash = self.env['l10n_it_forfettario.dashboard'].create({
            'company_id': self.company.id, 'year': year})
        html, need = dash._payment_calendar(self.company, year, 1000.0)

        # 1000 - 600 = 400 dopo marzo, 400 - 900 = -500 dopo giugno
        today = date.today()
        months = 12 + 6 - today.month + 1
        self.assertAlmostEqual(need, round(500.0 / months, 2), 2)
        self.assertIn('text-danger', html)
        self.assertIn('600', html)

        _html, covered = dash._payment_calendar(self.company, year, 1500.0)
        self.assertEqual(covered, 0.0)
        self.assertTrue(dash.payment_calendar)

    def test_calendario_conta_gli_arretrati(self):
        self._deadline(300.0, due=date(self.year - 1, 11, 30))
        dash = self.env['l10n_it_forfettario.dashboard'].create({
            'company_id': self.company.id, 'year': self.year})
        html, need = dash._payment_calendar(self.company, self.year, 0.0)
        self.assertIn('Arretrati', html)
        self.assertAlmostEqual(need, 300.0, 2)

    # --- promemoria di accantonamento --------------------------------------

    def _reminders(self, move):
        return move.activity_ids.filtered(lambda a: a.summary == 'Accantona sul salvadanaio')

    def test_incasso_crea_promemoria(self):
        self.company.l10n_it_forfettario_salvadanaio_journal_id = self.salvadanaio
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self.assertFalse(self._reminders(move))
        self._pay(move)
        self.assertEqual(len(self._reminders(move)), 1)
        # 10% INPS + 15% sul resto = 23,5%
        self.assertIn('235', self._reminders(move).note)
        move._invoice_paid_hook()
        self.assertEqual(len(self._reminders(move)), 1, "nessun doppione")

    def test_promemoria_disattivabile(self):
        self.company.write({
            'l10n_it_forfettario_salvadanaio_journal_id': self.salvadanaio.id,
            'l10n_it_forfettario_set_aside_reminder': False,
        })
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move)
        self.assertFalse(self._reminders(move))

    def test_niente_promemoria_senza_conto_salvadanaio(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move)
        self.assertFalse(self._reminders(move))

    # --- importazione movimenti bancari ------------------------------------

    def _import(self, content, filename='movimenti.csv', journal=None):
        if isinstance(content, str):
            content = content.encode()
        return self.env['l10n_it_forfettario.statement.import'].create({
            'journal_id': (journal or self.bank).id,
            'data_file': base64.b64encode(content),
            'filename': filename,
        })

    def _statement_lines(self, journal=None):
        return self.env['account.bank.statement.line'].search([
            ('journal_id', '=', (journal or self.bank).id)])

    CSV = (
        "Banca di prova;;;\n"
        "Saldo;;;90,00\n"
        "Data contabile;Descrizione;Accrediti;Addebiti\n"
        ";Saldo iniziale;;\n"
        "10/01/%(y)s;Bonifico cliente;1.234,56;\n"
        "15/01/%(y)s;Pagamento delega F24;;-747,74\n"
        "20/01/%(y)s;Canone;;30,00\n"
    )

    def test_import_csv(self):
        before = self._balance(self.bank)
        wizard = self._import(self.CSV % {'y': self.year})
        wizard.action_preview()
        self.assertEqual(wizard.state, 'preview')
        self.assertFalse(self._statement_lines(), "il controllo non scrive nulla")

        wizard.action_import()
        lines = self._statement_lines().sorted('date')
        self.assertEqual(lines.mapped('amount'), [1234.56, -747.74, -30.0])
        self.assertEqual(lines[0].date, date(self.year, 1, 10))
        self.assertAlmostEqual(self._balance(self.bank) - before, 456.82, 2)

    def test_import_ripetuto_non_duplica(self):
        self._import(self.CSV % {'y': self.year}).action_import()
        self._import(self.CSV % {'y': self.year}).action_import()
        self.assertEqual(len(self._statement_lines()), 3)

    def test_import_salta_i_movimenti_registrati_a_mano(self):
        # un F24 già registrato dallo scadenziario due giorni prima della banca
        deadline = self._deadline(747.74)
        self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id, 'amount': 747.74,
            'payment_date': date(self.year, 1, 13),
            'register_move': True, 'journal_id': self.bank.id,
            'account_id': self.tax_account.id,
        }).action_apply()
        self._import(self.CSV % {'y': self.year}).action_import()
        self.assertEqual(sorted(self._statement_lines().mapped('amount')), [-30.0, 1234.56])

    def test_import_excel_della_banca(self):
        import openpyxl
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(['', '', 'Intestatario', 'Mario Rossi'])
        sheet.append([])
        sheet.append(['Data contabile', 'Data valuta', 'Descrizione', 'Accrediti', 'Addebiti',
                      'Descrizione estesa'])
        sheet.append(['', '', 'Saldo contabile iniziale', '', 90.0, ''])
        sheet.append([datetime(self.year, 2, 3), datetime(self.year, 2, 3),
                      'DISPOSIZIONE DI GIROCONTO', 50.0, None, 'Da C/C 123'])
        sheet.append([datetime(self.year, 2, 5), datetime(self.year, 2, 5),
                      'PAGAMENTO DELEGA F24', None, -747.74, ''])
        buffer = io.BytesIO()
        book.save(buffer)

        self._import(buffer.getvalue(), filename='Movimenti.xlsx').action_import()
        lines = self._statement_lines().sorted('date')
        self.assertEqual(lines.mapped('amount'), [50.0, -747.74])
        self.assertEqual(lines[0].payment_ref, 'DISPOSIZIONE DI GIROCONTO - Da C/C 123')

    def test_import_file_senza_intestazioni(self):
        wizard = self._import("uno;due;tre\n1;2;3\n")
        with self.assertRaises(UserError):
            wizard.action_preview()

    # --- versione e novità -------------------------------------------------

    def test_pagina_versione_e_novita(self):
        from odoo.addons.l10n_it_forfettario.models.guide import changelog_to_html
        html = changelog_to_html(
            "# Changelog\n\nintro\n\n## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n\n"
            "### Added\n\n- **Uno** con `codice` e <script>\n- due\n")
        self.assertNotIn('Unreleased', html, "le sezioni vuote non si mostrano")
        self.assertIn('<strong>Uno</strong>', html)
        self.assertIn('<code>codice</code>', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertEqual(html.count('<li>'), 2)

        page = self.env['l10n_it_forfettario.guide'].create({})
        self.assertTrue(page.module_version.startswith('18.0.'))
        self.assertIn('Prima versione pubblica', page.changelog)
        # il menu apre un record non salvato: i valori devono arrivare anche lì
        form = Form(self.env['l10n_it_forfettario.guide'],
                    view='l10n_it_forfettario.view_l10n_it_forfettario_about_form')
        self.assertTrue(form.module_version.startswith('18.0.'))
        self.assertIn('Prima versione pubblica', form.changelog)
        arch = self.env.ref('l10n_it_forfettario.view_l10n_it_forfettario_about_form').arch
        self.assertIn('https://github.com/MindContact/l10n_it_forfettario', arch)

    # --- archivio F24 ------------------------------------------------------

    def _file(self, name, **vals):
        return self.env['ir.attachment'].create({
            'name': name, 'datas': base64.b64encode(b'%PDF-1.4 prova'), **vals})

    def test_f24_collega_scadenze_e_quietanza(self):
        saldo = self._deadline(400.0)
        acconto = self._deadline(600.0)
        (saldo | acconto).action_mark_paid()
        quietanza = self._file('quietanza.pdf')
        f24 = self.env['l10n_it_forfettario.f24'].create({
            'payment_date': date(self.year, 6, 30), 'amount': 1000.0,
            'deadline_ids': [(6, 0, (saldo | acconto).ids)],
            'attachment_ids': [(6, 0, quietanza.ids)],
        })
        self.assertIn('F24 del', f24.name)
        self.assertEqual(saldo.f24_id, f24)
        self.assertAlmostEqual(f24.amount_deadlines, 1000.0, 2)
        self.assertEqual(f24.amount_difference, 0.0)
        self.assertEqual((quietanza.res_model, quietanza.res_id), (f24._name, f24.id),
                         "il file caricato va legato all'F24")
        f24.unlink()
        self.assertTrue(saldo.exists(), "eliminare l'F24 non elimina le scadenze")

    def test_pacchetto_contiene_gli_f24(self):
        paid = self._deadline(400.0)
        paid.write({'state': 'paid', 'amount_paid': 400.0,
                    'payment_date': date(self.year, 6, 30)})
        f24 = self.env['l10n_it_forfettario.f24'].create({
            'payment_date': date(self.year, 6, 30), 'amount': 400.0,
            'deadline_ids': [(6, 0, paid.ids)],
            'attachment_ids': [(6, 0, self._file('delega.pdf').ids)],
        })
        # un file allegato direttamente alla scadenza, dalla graffetta
        self._file('quietanza-scadenza.pdf', res_model=paid._name, res_id=paid.id)

        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id, 'year': self.year})
        files = wizard._package_files()
        names = [n for n in files if n.startswith('F24/')]
        self.assertTrue(any(n.endswith('delega.pdf') for n in names), names)
        self.assertTrue(any(n.endswith('quietanza-scadenza.pdf') for n in names), names)
        self.assertIn(f24.name, files['versamenti.csv'].decode('utf-8-sig'))
