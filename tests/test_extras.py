# -*- coding: utf-8 -*-

import base64
import io
import zipfile
from datetime import date

from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestExtras(ForfettarioCommon):
    """Prospetto LM, pacchetto per il commercialista, simulatore inverso,
    accantonamento per fattura, ritenute e abbinamento con la banca."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Deadline = cls.env['l10n_it_forfettario.tax.deadline']

    def _paid_deadline(self, tax_type, amount, year=None, paid_on=None):
        paid_on = paid_on or date(self.year, 6, 30)
        return self.Deadline.create({
            'name': tax_type, 'company_id': self.company.id,
            'year': year or self.year, 'tax_type': tax_type, 'date_due': paid_on,
            'amount': amount, 'amount_paid': amount, 'state': 'paid',
            'payment_date': paid_on,
        })

    def _wizard(self):
        return self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id, 'year': self.year})

    # --- prospetto per la dichiarazione ------------------------------------

    def test_prospetto_lm_deduce_il_versato(self):
        move = self._create_invoice(10000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 20))
        self._paid_deadline('inps_saldo', 500.0)
        # acconto per quest'anno: sta fra le scadenze dell'anno prima
        self._paid_deadline('imposta_acconto_1', 400.0, year=self.year - 1)

        lm = self._wizard()._get_report_data()['declaration']
        self.assertAlmostEqual(lm['gross_income'], 10000.0, 2)
        self.assertAlmostEqual(lm['contributions'], 500.0, 2)
        self.assertAlmostEqual(lm['net_income'], 9500.0, 2)
        self.assertAlmostEqual(lm['imposta'], 1425.0, 2)
        self.assertAlmostEqual(lm['advances'], 400.0, 2)
        self.assertAlmostEqual(lm['debit'], 1025.0, 2)
        self.assertEqual(lm['credit'], 0.0)
        self.assertFalse(lm['rr'])

    def test_prospetto_rr_per_commercianti(self):
        self.company.write({
            'l10n_it_forfettario_inps_type': 'commercianti',
            'l10n_it_forfettario_inps_rate': 24.0,
            'l10n_it_forfettario_inps_fixed': 4000.0,
            'l10n_it_forfettario_inps_minimale': 18000.0,
        })
        move = self._create_invoice(20000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 20))
        rr = self._wizard()._get_report_data()['declaration']['rr']
        self.assertAlmostEqual(rr['excess'], 2000.0, 2)
        self.assertAlmostEqual(rr['fixed'], 4000.0, 2)
        self.assertAlmostEqual(rr['variable'], 480.0, 2)
        self.assertAlmostEqual(rr['balance'], 480.0, 2)

    # --- pacchetto per il commercialista -----------------------------------

    def test_pacchetto_contiene_quadro_elenchi_e_allegati(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 20))
        self.env['ir.attachment'].create({
            'name': 'fattura.xml', 'res_model': 'account.move', 'res_id': move.id,
            'datas': base64.b64encode(b'<FatturaElettronica/>'),
        })
        self._paid_deadline('inps_saldo', 500.0)

        wizard = self._wizard()
        action = wizard.action_download_package()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        attachment = self.env['ir.attachment'].search([
            ('res_model', '=', wizard._name), ('res_id', '=', wizard.id)])
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(attachment.datas))) as archive:
            names = archive.namelist()
            self.assertIn('Quadro Fiscale %s.pdf' % self.year, names)
            self.assertIn('fatture_fornitori.csv', names)
            self.assertTrue(any(
                n.startswith('Fatture emesse/') and n.endswith('fattura.xml') for n in names))
            emesse = archive.read('fatture_emesse.csv').decode('utf-8-sig')
            self.assertIn(move.name, emesse)
            self.assertIn('inps_saldo', archive.read('versamenti.csv').decode('utf-8-sig'))

    # --- dashboard ---------------------------------------------------------

    def test_dashboard_criterio_e_accantonamento_al_netto_del_versato(self):
        move = self._create_invoice(12000.0, invoice_date=date(self.year, 1, 10))
        self._pay(move, payment_date=date(self.year, 1, 20))
        Dashboard = self.env['l10n_it_forfettario.dashboard']
        before = Dashboard.create({'company_id': self.company.id, 'year': self.year})
        self.assertEqual(before.deduction_basis, 'maturato')
        self.assertEqual(before.taxes_paid_for_year, 0.0)
        full = before.monthly_set_aside

        self._paid_deadline('imposta_acconto_1', 600.0, year=self.year - 1)
        after = Dashboard.create({'company_id': self.company.id, 'year': self.year})
        self.assertAlmostEqual(after.taxes_paid_for_year, 600.0, 2)
        self.assertLess(after.monthly_set_aside, full)

    # --- simulatore inverso ------------------------------------------------

    def test_simulatore_inverso(self):
        # netto = R - 10% INPS - 15% sul 90% = 76,5% di R
        sim = self.env['l10n_it_forfettario.simulator'].create({
            'company_id': self.company.id, 'year': self.year, 'target_net': 7650.0})
        self.assertAlmostEqual(sim.required_revenue, 10000.0, 1)
        self.assertAlmostEqual(sim.required_extra, 10000.0, 1)
        self.assertFalse(sim.required_over_threshold)

        sim.target_net = 80000.0
        self.assertTrue(sim.required_over_threshold)

    # --- accantonamento per fattura ----------------------------------------

    def test_accantonamento_suggerito_in_fattura(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        # 10% INPS + 15% sul 90% = 23,5% di ogni incasso
        self.assertAlmostEqual(move.l10n_it_forfettario_set_aside_suggested, 235.0, 2)
        bill = self._create_invoice(
            1000.0, invoice_date=date(self.year, 3, 1), move_type='in_invoice')
        self.assertEqual(bill.l10n_it_forfettario_set_aside_suggested, 0.0)

    # --- ritenute ----------------------------------------------------------

    def test_avviso_ritenuta_su_fattura_fornitore(self):
        ritenuta = self.env['account.tax'].create({
            'name': 'Ritenuta 20%', 'amount': -20.0, 'amount_type': 'percent',
            'type_tax_use': 'purchase', 'company_id': self.company.id,
        })
        bill = self._create_invoice(
            225.0, invoice_date=date(self.year, 7, 31), move_type='in_invoice', post=False)
        self.assertFalse(bill.l10n_it_forfettario_withholding_warning)
        bill.invoice_line_ids.tax_ids = ritenuta
        self.assertTrue(bill.l10n_it_forfettario_withholding_warning)

    # --- abbinamento con la banca ------------------------------------------

    def _open(self, name, amount, due):
        return self.Deadline.create({
            'name': name, 'company_id': self.company.id, 'year': due.year - 1,
            'tax_type': 'other', 'date_due': due, 'amount': amount})

    def test_abbinamento_f24_cumulativo(self):
        saldo = self._open('Saldo', 300.0, date(2027, 6, 30))
        acconto = self._open('Acconto', 200.25, date(2027, 6, 30))
        altra = self._open('Novembre', 999.0, date(2027, 11, 30))
        wizard = self.env['l10n_it_forfettario.bank.match'].create({
            'company_id': self.company.id,
            'statement_text': "02/07/2027; -500,25; Delega F24 Entratel\n"
                              "03/07/2027; 77,00; Addebito sconosciuto\n"
                              "riga senza senso\n",
        })
        wizard.action_preview()
        self.assertEqual(saldo.state, 'confirmed')
        self.assertIn('Saldo', wizard.result)
        self.assertIn('sconosciuto', wizard.result)
        self.assertIn('riga senza senso', wizard.result)

        wizard.action_apply()
        for deadline in saldo | acconto:
            self.assertEqual(deadline.state, 'paid')
            self.assertEqual(deadline.payment_date, date(2027, 7, 2))
            self.assertEqual(deadline.payment_ref, 'Delega F24 Entratel')
        self.assertAlmostEqual(acconto.amount_paid, 200.25, 2)
        self.assertEqual(altra.state, 'confirmed')

    def test_abbinamento_preferisce_la_scadenza_singola_e_vicina(self):
        vicina = self._open('Vicina', 100.0, date(2027, 6, 30))
        lontana = self._open('Lontana', 100.0, date(2027, 2, 16))
        wizard = self.env['l10n_it_forfettario.bank.match'].create({
            'company_id': self.company.id,
            'statement_text': "30/06/2027\t100.00\tF24",
        })
        wizard.action_apply()
        self.assertEqual(vicina.state, 'paid')
        self.assertEqual(lontana.state, 'confirmed')

    # --- convivenza con il bollo OCA -----------------------------------------

    def test_bollo_oca_alimenta_le_scadenze(self):
        """Con ``l10n_it_account_stamp`` il bollo è suo, ma compenso e scadenze restano giusti."""
        if not self.oca_stamp:
            self.skipTest("richiede il modulo OCA l10n_it_account_stamp")
        tax = self.env['account.tax'].create({
            'name': 'Non soggetta (test bollo OCA)', 'amount': 0.0,
            'amount_type': 'percent', 'type_tax_use': 'sale',
            'company_id': self.company.id,
        })
        stamp = self.env['product.product'].create({
            'name': 'Bollo OCA', 'type': 'service', 'list_price': 2.0,
            'taxes_id': [(6, 0, tax.ids)],
            'property_account_income_id': self.company_data['default_account_revenue'].id,
            'property_account_expense_id': self.company_data['default_account_expense'].id,
            'l10n_it_account_stamp_is_stamp': True,
            'l10n_it_account_stamp_auto_compute': True,
            'l10n_it_account_stamp_tax_apply_min_total_base': 77.47,
            'l10n_it_account_stamp_stamp_duty_apply_tax_ids': [(6, 0, tax.ids)],
        })
        self.company.l10n_it_account_stamp_stamp_duty_product_id = stamp

        move = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner_a.id,
            'company_id': self.company.id,
            'invoice_date': date(self.year, 2, 1),
            'invoice_line_ids': [(0, 0, {
                'name': 'Prestazione', 'quantity': 1.0, 'price_unit': 100.0,
                'tax_ids': [(6, 0, tax.ids)],
            })],
        })
        self.assertEqual(move.l10n_it_stamp_duty, 2.0, "i Dati Bollo li calcola il modulo OCA")
        move.action_post()
        self.assertEqual(move.l10n_it_forfettario_taxable_revenue, 100.0,
                         "il bollo OCA non è compenso")
        self.assertFalse(move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.bollo_product), "nessuna seconda riga di bollo")
        deadlines = self.env['l10n_it_forfettario.tax.deadline']._generate_bollo(
            self.company, self.year)
        self.assertEqual(sum(deadlines.mapped('amount')), 2.0)

