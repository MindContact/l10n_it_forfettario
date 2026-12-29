# -*- coding: utf-8 -*-

import base64
import io
import zipfile
from datetime import date
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import ForfettarioCommon

IMPORT = 'odoo.addons.l10n_it_forfettario.models.statement_import'
MATCH = 'odoo.addons.l10n_it_forfettario.models.bank_match'


@tagged('post_install', '-at_install')
class TestSecurity(ForfettarioCommon):
    """Confini fra aziende e utenti, e file che arrivano da fuori."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bank = cls.company_data['default_journal_bank']
        cls.other = cls.setup_other_company()['company']

    def _as_company(self, model, company):
        return self.env[model].with_user(self.env.user).with_context(
            allowed_company_ids=company.ids)

    # --- dati di un'altra azienda ------------------------------------------

    def test_requisiti_visibili_solo_alla_propria_azienda(self):
        Requirements = self.env['l10n_it_forfettario.requirements']
        mine = Requirements.create({'company_id': self.company.id, 'year': 2031})
        theirs = Requirements.create({'company_id': self.other.id, 'year': 2031})
        visible = self._as_company(Requirements._name, self.company).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(theirs, visible)

    def test_documenti_di_integrazione_visibili_solo_alla_propria_azienda(self):
        self.company.l10n_it_forfettario_reverse_charge = True
        self.company.country_id = self.env.ref('base.it')
        bill = self._create_invoice(
            100.0, invoice_date=date(self.year, 3, 10), move_type='in_invoice',
            partner=self.partner_eu, post=False)
        bill.l10n_it_forfettario_rc_kind = 'service'
        bill.action_post()
        Doc = self.env['l10n_it_forfettario.integration.doc']
        doc = Doc.browse(bill.action_l10n_it_forfettario_create_integration_doc()['res_id'])
        self.assertIn(doc, self._as_company(Doc._name, self.company).search([]))
        self.assertNotIn(doc, self._as_company(Doc._name, self.other).search([]))

    def test_salvadanaio_di_un_altra_azienda_non_si_imposta(self):
        Setup = self._as_company('l10n_it_forfettario.salvadanaio.setup', self.company)
        with self.assertRaises(AccessError):
            Setup.create({'company_id': self.other.id, 'journal_id': self.bank.id}).action_apply()
        self.assertFalse(self.other.l10n_it_forfettario_salvadanaio_journal_id)

    def test_salvadanaio_con_registro_di_un_altra_azienda(self):
        foreign = self.env['account.journal'].create({
            'name': 'Banca altrui', 'type': 'bank', 'code': 'ALTR', 'company_id': self.other.id})
        wizard = self.env['l10n_it_forfettario.salvadanaio.setup'].create({
            'company_id': self.company.id, 'journal_id': foreign.id})
        with self.assertRaises(UserError):
            wizard.action_apply()
        self.assertFalse(self.company.l10n_it_forfettario_salvadanaio_journal_id)

    def test_conto_imposte_lo_cambia_solo_il_responsabile(self):
        first = self.company_data['default_account_expense']
        second = first.copy()
        self.company.l10n_it_forfettario_tax_account_id = first
        clerk = new_test_user(
            self.env, 'contabile', groups='account.group_account_user',
            company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        deadline = self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo imposta', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30), 'amount': 100.0,
        })
        self.env['l10n_it_forfettario.deadline.payment'].with_user(clerk).create({
            'deadline_id': deadline.id, 'amount': 100.0,
            'payment_date': date(self.year, 6, 30), 'register_move': True,
            'journal_id': self.bank.id, 'account_id': second.id,
        }).action_apply()
        self.assertEqual(deadline.state, 'paid')
        self.assertEqual(self.company.l10n_it_forfettario_tax_account_id, first)

    # --- file di altri utenti ----------------------------------------------

    def test_f24_non_si_appropria_dei_file_altrui(self):
        other_user = new_test_user(
            self.env, 'collega', groups='account.group_account_user',
            company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        foreign = self.env['ir.attachment'].with_user(other_user).create({
            'name': 'bozza-riservata.pdf', 'datas': base64.b64encode(b'%PDF-1.4 riservato')})
        f24 = self.env['l10n_it_forfettario.f24'].create({
            'payment_date': date(self.year, 6, 30), 'amount': 10.0,
            'attachment_ids': [(6, 0, foreign.ids)],
        })
        self.assertFalse(foreign.sudo().res_id, "il file di un altro utente resta suo")
        self.assertNotEqual(foreign.sudo().res_model, f24._name)

    # --- file per il commercialista ----------------------------------------

    def test_csv_senza_formule(self):
        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id, 'year': self.year})
        text = wizard._package_csv(
            ['Fornitore', 'Numero', 'Importo'],
            [["=HYPERLINK(\"http://example.com\")", '@SUM(A1)', -12.5],
             ['Rossi & Figli', '+39 0125', 7.0]]).decode('utf-8-sig')
        lines = text.splitlines()
        self.assertTrue(lines[1].startswith("\"'=HYPERLINK"), lines[1])
        self.assertIn(";'@SUM(A1);-12.5", lines[1])
        self.assertEqual(lines[2], "Rossi & Figli;'+39 0125;7.0")

    # --- file caricati -----------------------------------------------------

    def _import(self, content, filename='movimenti.csv'):
        return self.env['l10n_it_forfettario.statement.import'].create({
            'journal_id': self.bank.id, 'filename': filename,
            'data_file': base64.b64encode(content),
        })

    def test_import_rifiuta_file_enormi(self):
        with patch(IMPORT + '.MAX_FILE_BYTES', 100):
            with self.assertRaises(UserError):
                self._import(b'Data;Descrizione;Importo\n' + b'x' * 200).action_preview()

    def test_import_rifiuta_troppe_righe(self):
        rows = ''.join('1%d/01/%s;Riga;1,00\n' % (i, self.year) for i in range(5))
        with patch(IMPORT + '.MAX_ROWS', 3):
            with self.assertRaises(UserError):
                self._import(('Data;Descrizione;Importo\n' + rows).encode()).action_preview()

    def test_import_rifiuta_excel_che_si_gonfia(self):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('xl/worksheets/sheet1.xml', b'0' * 100000)
        self.assertLess(len(packed.getvalue()), 2000)
        with patch(IMPORT + '.MAX_UNPACKED_BYTES', 50000):
            with self.assertRaises(UserError):
                self._import(packed.getvalue(), 'movimenti.xlsx').action_preview()

    def test_abbinamento_rifiuta_un_estratto_intero(self):
        text = ''.join('0%d/07/%s; 10,00; F24\n' % (i, self.year) for i in range(1, 5))
        wizard = self.env['l10n_it_forfettario.bank.match'].create({
            'company_id': self.company.id, 'statement_text': text})
        with patch(MATCH + '.MATCH_MAX_LINES', 2):
            with self.assertRaises(UserError):
                wizard.action_preview()
