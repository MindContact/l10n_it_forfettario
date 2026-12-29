# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestPerLineVatRates(ForfettarioCommon):
    """Aliquote IVA per riga sulle fatture estere."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.l10n_it_forfettario_reverse_charge = True
        cls.company.country_id = cls.env.ref('base.it')

    def _bill(self, amounts, post=False):
        return self.env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': self.partner_eu.id,
            'company_id': self.company.id,
            'invoice_date': date(self.year, 3, 10),
            'invoice_line_ids': [(0, 0, {
                'name': 'Riga %s' % idx,
                'quantity': 1.0,
                'price_unit': amount,
                'tax_ids': [(5, 0, 0)],
            }) for idx, amount in enumerate(amounts, start=1)],
        })

    def test_aliquota_ereditata_dal_documento(self):
        bill = self._bill([100.0, 200.0])
        rates = bill.invoice_line_ids.mapped('l10n_it_forfettario_rc_vat_rate')
        self.assertEqual(set(rates), {22.0})
        self.assertFalse(bill.l10n_it_forfettario_rc_mixed_rates)

    def test_imposta_e_somma_delle_righe(self):
        bill = self._bill([100.0, 200.0])
        self.assertAlmostEqual(bill.l10n_it_forfettario_rc_vat_amount, 66.0, 2)

    def test_aliquote_miste(self):
        """Righe ad aliquote diverse: l'imposta è la somma dei calcoli di riga."""
        bill = self._bill([100.0, 200.0])
        lines = bill.invoice_line_ids
        lines[0].l10n_it_forfettario_rc_vat_rate = 10.0

        self.assertTrue(bill.l10n_it_forfettario_rc_mixed_rates)
        self.assertAlmostEqual(
            bill.l10n_it_forfettario_rc_vat_amount, 10.0 + 44.0, 2)

    def test_riga_non_prodotto_esclusa(self):
        bill = self._bill([100.0])
        bill.write({'invoice_line_ids': [(0, 0, {
            'display_type': 'line_note',
            'name': 'Nota di riga',
        })]})
        note = bill.invoice_line_ids.filtered(lambda l: l.display_type == 'line_note')
        self.assertEqual(note.l10n_it_forfettario_rc_vat_amount, 0.0)
        self.assertAlmostEqual(bill.l10n_it_forfettario_rc_vat_amount, 22.0, 2)

    def test_flag_disattivo_azzera_le_righe(self):
        bill = self._bill([100.0])
        bill.l10n_it_forfettario_reverse_charge = False
        self.assertEqual(
            sum(bill.invoice_line_ids.mapped('l10n_it_forfettario_rc_vat_amount')), 0.0)
        self.assertEqual(bill.l10n_it_forfettario_rc_vat_amount, 0.0)

    def test_scadenza_usa_la_somma_di_riga(self):
        bill = self._bill([100.0, 200.0])
        bill.invoice_line_ids[0].l10n_it_forfettario_rc_vat_rate = 10.0
        bill.action_post()
        deadline = self.env['l10n_it_forfettario.tax.deadline']._generate_reverse_charge(
            self.company, self.year)
        self.assertAlmostEqual(deadline.amount, 54.0, 2)


@tagged('post_install', '-at_install')
class TestThresholdChart(ForfettarioCommon):
    """Cumulato del fatturato verso gli 85.000 €."""

    def test_cumulato_progressivo(self):
        self._create_invoice(10000.0, invoice_date=date(self.year, 1, 15))
        self._create_invoice(5000.0, invoice_date=date(self.year, 2, 15))

        rows = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('year', '=', self.year),
            ('flow_type', '=', 'invoice'),
        ], order='date asc')
        self.assertAlmostEqual(rows[0].amount_cumulative, 10000.0, 2)
        self.assertAlmostEqual(rows[1].amount_cumulative, 15000.0, 2)

    def test_margine_sulla_soglia(self):
        self._create_invoice(10000.0, invoice_date=date(self.year, 1, 15))
        row = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'invoice'),
        ], limit=1)
        self.assertAlmostEqual(row.threshold_left, 75000.0, 2)

    def test_cumulato_solo_sul_fatturato(self):
        """Scadenze e lavori previsti non entrano nel progressivo della soglia."""
        self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 1000.0,
        })
        row = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'tax'),
        ], limit=1)
        self.assertFalse(row.amount_cumulative)

    def test_anni_separati(self):
        self._create_invoice(10000.0, invoice_date=date(self.year - 1, 6, 1))
        self._create_invoice(3000.0, invoice_date=date(self.year, 1, 15))
        row = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'invoice'),
            ('year', '=', self.year),
        ], limit=1)
        self.assertAlmostEqual(
            row.amount_cumulative, 3000.0, 2,
            "il progressivo riparte da zero a ogni anno d'imposta")


@tagged('post_install', '-at_install')
class TestDeadlinePayment(ForfettarioCommon):
    """Abbinamento dei versamenti ai movimenti bancari."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Deadline = cls.env['l10n_it_forfettario.tax.deadline']

    def _deadline(self, amount=1000.0):
        return self.Deadline.create({
            'name': 'Saldo Imposta Sostitutiva',
            'company_id': self.company.id,
            'year': self.year,
            'tax_type': 'imposta_saldo',
            'date_due': date(self.year, 6, 30),
            'amount': amount,
        })

    def _bank_move(self, amount, move_date=None):
        """Uscita di banca registrata: è l'F24 già pagato."""
        journal = self.company_data['default_journal_bank']
        move = self.env['account.move'].create({
            'move_type': 'entry',
            'journal_id': journal.id,
            'company_id': self.company.id,
            'date': move_date or date(self.year, 6, 30),
            'ref': 'F24 giugno',
            'line_ids': [
                (0, 0, {
                    'name': 'F24',
                    'account_id': journal.default_account_id.id,
                    'debit': 0.0,
                    'credit': amount,
                }),
                (0, 0, {
                    'name': 'F24',
                    'account_id': self.company_data['default_account_expense'].id,
                    'debit': amount,
                    'credit': 0.0,
                }),
            ],
        })
        move.action_post()
        return move

    def test_movimento_proposto_fra_i_candidati(self):
        deadline = self._deadline()
        move = self._bank_move(1000.0)
        candidates = deadline._find_candidate_payments()
        self.assertIn(move.line_ids.filtered(lambda l: l.credit > 0), candidates)

    def test_movimento_fuori_finestra_escluso(self):
        deadline = self._deadline()
        self._bank_move(1000.0, move_date=date(self.year, 1, 5))
        self.assertFalse(deadline._find_candidate_payments())

    def test_entrata_non_e_un_versamento(self):
        deadline = self._deadline()
        journal = self.company_data['default_journal_bank']
        move = self.env['account.move'].create({
            'move_type': 'entry',
            'journal_id': journal.id,
            'company_id': self.company.id,
            'date': date(self.year, 6, 30),
            'line_ids': [
                (0, 0, {'name': 'Incasso', 'account_id': journal.default_account_id.id,
                        'debit': 1000.0, 'credit': 0.0}),
                (0, 0, {'name': 'Incasso',
                        'account_id': self.company_data['default_account_revenue'].id,
                        'debit': 0.0, 'credit': 1000.0}),
            ],
        })
        move.action_post()
        self.assertFalse(deadline._find_candidate_payments())

    def test_registrazione_chiude_la_scadenza(self):
        deadline = self._deadline()
        move = self._bank_move(1000.0)
        line = move.line_ids.filtered(lambda l: l.credit > 0)

        wizard = self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id,
            'move_line_id': line.id,
            'amount': 1000.0,
            'payment_date': date(self.year, 6, 30),
            'payment_ref': 'F24 giugno',
        })
        wizard.action_apply()

        self.assertEqual(deadline.state, 'paid')
        self.assertEqual(deadline.amount_paid, 1000.0)
        self.assertEqual(deadline.move_id, move)
        self.assertEqual(deadline.payment_ref, 'F24 giugno')

    def test_versamento_parziale_lascia_aperta(self):
        deadline = self._deadline()
        wizard = self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id,
            'amount': 400.0,
            'payment_date': date(self.year, 6, 30),
        })
        wizard.action_apply()

        self.assertEqual(deadline.state, 'confirmed')
        self.assertAlmostEqual(deadline.amount_residual, 600.0, 2)

    def test_importo_non_positivo_rifiutato(self):
        deadline = self._deadline()
        wizard = self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': deadline.id,
            'amount': 0.0,
            'payment_date': date(self.year, 6, 30),
        })
        with self.assertRaises(UserError):
            wizard.action_apply()

    def test_movimento_gia_usato_non_riproposto(self):
        first = self._deadline()
        second = self._deadline()
        move = self._bank_move(1000.0)
        line = move.line_ids.filtered(lambda l: l.credit > 0)

        self.env['l10n_it_forfettario.deadline.payment'].create({
            'deadline_id': first.id,
            'move_line_id': line.id,
            'amount': 1000.0,
            'payment_date': date(self.year, 6, 30),
        }).action_apply()

        self.assertNotIn(line, second._find_candidate_payments(),
                         "un F24 non può pagare due scadenze")


@tagged('post_install', '-at_install')
class TestIntegrationDoc(ForfettarioCommon):
    """Documento di integrazione TD17 / TD18 / TD19."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.l10n_it_forfettario_reverse_charge = True
        cls.company.country_id = cls.env.ref('base.it')

    def _bill(self, partner=None, kind='service', amount=100.0):
        bill = self._create_invoice(
            amount, invoice_date=date(self.year, 3, 10), move_type='in_invoice',
            partner=partner or self.partner_eu, post=False)
        bill.l10n_it_forfettario_rc_kind = kind
        if kind == 'goods':
            bill.l10n_it_forfettario_reverse_charge = True
        bill.action_post()
        return bill

    def test_servizi_esteri_sono_td17(self):
        doc = self._bill().action_l10n_it_forfettario_create_integration_doc()
        record = self.env['l10n_it_forfettario.integration.doc'].browse(doc['res_id'])
        self.assertEqual(record.document_type, 'TD17')

    def test_beni_intra_ue_sono_td18(self):
        bill = self._bill(kind='goods')
        record = self.env['l10n_it_forfettario.integration.doc'].browse(
            bill.action_l10n_it_forfettario_create_integration_doc()['res_id'])
        self.assertEqual(record.document_type, 'TD18')

    def test_beni_extra_ue_sono_td19(self):
        bill = self._bill(partner=self.partner_extra, kind='goods')
        record = self.env['l10n_it_forfettario.integration.doc'].browse(
            bill.action_l10n_it_forfettario_create_integration_doc()['res_id'])
        self.assertEqual(record.document_type, 'TD19')

    def test_importi_dalla_fattura(self):
        bill = self._bill()
        record = self.env['l10n_it_forfettario.integration.doc'].browse(
            bill.action_l10n_it_forfettario_create_integration_doc()['res_id'])
        self.assertAlmostEqual(record.amount_base, 100.0, 2)
        self.assertAlmostEqual(record.amount_vat, 22.0, 2)
        self.assertEqual(record.partner_id, self.partner_eu)

    def test_numerazione_progressiva(self):
        record = self.env['l10n_it_forfettario.integration.doc'].browse(
            self._bill().action_l10n_it_forfettario_create_integration_doc()['res_id'])
        self.assertNotEqual(record.name, 'Nuovo')
        self.assertIn('INT/', record.name)

    def test_un_solo_documento_per_fattura(self):
        bill = self._bill()
        first = bill.action_l10n_it_forfettario_create_integration_doc()['res_id']
        second = bill.action_l10n_it_forfettario_create_integration_doc()['res_id']
        self.assertEqual(first, second, "il secondo clic riapre lo stesso documento")

    def test_fattura_senza_reverse_charge_rifiutata(self):
        bill = self._create_invoice(
            100.0, move_type='in_invoice', partner=self.partner_a, post=False)
        bill.action_post()
        with self.assertRaises(UserError):
            bill.action_l10n_it_forfettario_create_integration_doc()

    def test_emissione(self):
        bill = self._bill()
        record = self.env['l10n_it_forfettario.integration.doc'].browse(
            bill.action_l10n_it_forfettario_create_integration_doc()['res_id'])
        record.action_confirm()
        self.assertEqual(record.state, 'done')

    def test_template_qweb_renderizza(self):
        bill = self._bill()
        record = self.env['l10n_it_forfettario.integration.doc'].browse(
            bill.action_l10n_it_forfettario_create_integration_doc()['res_id'])
        html = self.env['ir.actions.report']._render_qweb_html(
            'l10n_it_forfettario.report_integration_document', record.ids)[0]
        self.assertIn(b'TD17', html)
        self.assertIn(b'inversione contabile', html)
