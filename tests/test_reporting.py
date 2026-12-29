# -*- coding: utf-8 -*-

from datetime import date

from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestReporting(ForfettarioCommon):
    """Vista SQL dell'andamento e quadro fiscale annuale."""

    # --- andamento entrate/uscite -------------------------------------------

    def test_fatturato_emesso_nella_vista(self):
        self._create_invoice(1000.0, invoice_date=date(self.year, 5, 1))
        rows = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'invoice'),
            ('year', '=', self.year),
        ])
        self.assertAlmostEqual(sum(rows.mapped('amount')), 1000.0, 2)

    def test_bollo_escluso_dalla_vista(self):
        """La vista deve concordare con il compenso forfettario, bollo escluso."""
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 5, 1),
                                    post=False)
        move.write({'invoice_line_ids': [(0, 0, {
            'product_id': self.bollo_product.id,
            'name': 'Marca da bollo',
            'quantity': 1.0,
            'price_unit': 2.0,
            'tax_ids': [(5, 0, 0)],
        })]})
        move.action_post()

        rows = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'invoice'),
            ('year', '=', self.year),
        ])
        self.assertAlmostEqual(sum(rows.mapped('amount')), 1000.0, 2)
        self.assertAlmostEqual(move.l10n_it_forfettario_taxable_revenue, 1000.0, 2)

    def test_lavori_previsti_ponderati_nella_vista(self):
        self.env['l10n_it_forfettario.expected.revenue'].create({
            'name': 'Lavoro', 'company_id': self.company.id,
            'partner_id': self.partner_a.id, 'amount': 1000.0,
            'probability': 40.0,
            'date_expected_invoice': date(self.year, 6, 1),
            'date_expected_payment': date(self.year, 7, 1),
        })
        # La cash.flow è una vista SQL: legge le tabelle, non la cache ORM.
        # Fuori dai test il flush avviene al confine della richiesta; qui va forzato.
        self.env.flush_all()
        rows = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'expected'),
        ])
        self.assertAlmostEqual(sum(rows.mapped('amount')), 400.0, 2)

    def test_scadenze_come_uscita(self):
        self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 1000.0,
        })
        rows = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'tax'),
        ])
        self.assertAlmostEqual(sum(rows.mapped('amount')), -1000.0, 2,
                               "le uscite hanno segno negativo")

    def test_scadenza_annullata_esclusa(self):
        deadline = self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'imposta_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 1000.0,
        })
        deadline.action_cancel()
        self.env.flush_all()  # la vista SQL deve vedere lo stato scritto, non la cache
        rows = self.env['l10n_it_forfettario.cash.flow'].search([
            ('company_id', '=', self.company.id),
            ('flow_type', '=', 'tax'),
        ])
        self.assertFalse(rows)

    def test_vista_in_sola_lettura(self):
        """Nessuno deve poter scrivere su una vista SQL."""
        self.assertFalse(self.env['l10n_it_forfettario.cash.flow']._auto)

    # --- quadro fiscale annuale ----------------------------------------------

    def test_dati_del_quadro_annuale(self):
        move = self._create_invoice(10000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 20))
        self.env['l10n_it_forfettario.tax.deadline'].create({
            'name': 'Saldo INPS', 'company_id': self.company.id, 'year': self.year,
            'tax_type': 'inps_saldo', 'date_due': date(self.year, 6, 30),
            'amount': 500.0, 'amount_paid': 500.0, 'state': 'paid',
            'payment_date': date(self.year, 6, 30),
        })

        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id,
            'year': self.year,
        })
        data = wizard._get_report_data()

        self.assertAlmostEqual(data['taxes']['revenue'], 10000.0, 2)
        self.assertEqual(data['invoice_count'], 1)
        self.assertEqual(data['invoices'][0]['move'], move)
        self.assertAlmostEqual(data['payments_total'], 500.0, 2)
        self.assertAlmostEqual(data['inps_paid'], 500.0, 2)
        self.assertTrue(data['cash_basis_label'])
        self.assertTrue(data['deduction_label'])

    def test_quadro_annuale_su_anno_vuoto(self):
        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id,
            'year': self.year - 5,
        })
        data = wizard._get_report_data()
        self.assertEqual(data['invoice_count'], 0)
        self.assertEqual(data['taxes']['total_taxes'], 0.0)

    def test_azione_di_stampa(self):
        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id,
            'year': self.year,
        })
        action = wizard.action_print()
        self.assertEqual(action['type'], 'ir.actions.report')
        self.assertEqual(
            action['report_name'], 'l10n_it_forfettario.report_annual_document')

    def test_template_qweb_renderizza(self):
        move = self._create_invoice(1000.0, invoice_date=date(self.year, 3, 1))
        self._pay(move, payment_date=date(self.year, 3, 20))
        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id,
            'year': self.year,
        })
        html = self.env['ir.actions.report']._render_qweb_html(
            'l10n_it_forfettario.report_annual_document', wizard.ids)[0]
        self.assertIn(b'Quadro Fiscale', html)

    def test_quadro_versamenti_in_ordine_e_colonne_complete(self):
        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        for name, paid_on, ref in (('Secondo', date(self.year, 11, 30), 'F24 novembre'),
                                   ('Primo', date(self.year, 6, 30), False)):
            Deadline.create({
                'name': name, 'company_id': self.company.id, 'year': self.year,
                'tax_type': 'other', 'date_due': paid_on, 'amount': 100.0,
                'amount_paid': 100.0, 'state': 'paid', 'payment_date': paid_on,
                'payment_ref': ref,
            })
        wizard = self.env['l10n_it_forfettario.annual.report'].create({
            'company_id': self.company.id,
            'year': self.year,
        })
        data = wizard._get_report_data()
        self.assertEqual(data['payments'].mapped('name'), ['Primo', 'Secondo'])
        self.assertAlmostEqual(data['competence_paid'], 200.0, 2)

        html = self.env['ir.actions.report']._render_qweb_html(
            'l10n_it_forfettario.report_annual_document', wizard.ids)[0].decode()
        # Dates follow the language format, never the raw ISO value
        self.assertNotIn('%s-06-30' % self.year, html)
        # A payment without F24 reference keeps its four cells: reference and
        # amount follow the description (last table, the payments one)
        row = html[html.rindex('Primo'):]
        row = row[:row.index('</tr>')]
        self.assertEqual(row.count('<td'), 2)
