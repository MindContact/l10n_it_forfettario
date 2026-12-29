# -*- coding: utf-8 -*-

from datetime import date

from unittest.mock import patch

from odoo.tests import Form, tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestAccountMove(ForfettarioCommon):
    """Righe automatiche, compenso imponibile e guardia sulle soglie."""

    def _invoice_form(self, amount):
        """Fattura costruita via Form, così gli onchange girano davvero."""
        move_form = Form(self.env['account.move'].with_context(
            default_move_type='out_invoice', default_company_id=self.company.id))
        move_form.partner_id = self.partner_a
        move_form.invoice_date = date(self.year, 6, 1)
        with move_form.invoice_line_ids.new() as line:
            line.name = 'Prestazione'
            line.quantity = 1.0
            line.price_unit = amount
            line.tax_ids.clear()
        return move_form.save()

    # --- marca da bollo ------------------------------------------------

    def test_bollo_sopra_soglia(self):
        self._skip_if_oca_stamp()
        move = self._invoice_form(100.0)
        bollo = move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.bollo_product)
        self.assertTrue(bollo, "oltre 77,47 € il bollo va aggiunto")
        self.assertEqual(bollo.price_unit, 2.0)

    def test_bollo_sotto_soglia(self):
        move = self._invoice_form(50.0)
        self.assertFalse(move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.bollo_product))

    def test_bollo_dichiarato_e_con_natura_iva(self):
        """Lo SdI vuole DatiBollo e una natura IVA su ogni riga, bollo compreso."""
        self._skip_if_oca_stamp()
        tax = self.env['account.tax'].create({
            'name': 'Forfettario N2.2', 'amount': 0.0, 'amount_type': 'percent',
            'type_tax_use': 'sale', 'company_id': self.company.id,
            'l10n_it_exempt_reason': 'N2.2', 'l10n_it_law_reference': 'art. 234',
        })
        move_form = Form(self.env['account.move'].with_context(
            default_move_type='out_invoice', default_company_id=self.company.id))
        move_form.partner_id = self.partner_a
        move_form.invoice_date = date(self.year, 6, 1)
        with move_form.invoice_line_ids.new() as line:
            line.name = 'Prestazione'
            line.price_unit = 100.0
            line.tax_ids.clear()
            line.tax_ids.add(tax)
        move = move_form.save()
        bollo = move.invoice_line_ids.filtered(lambda l: l.product_id == self.bollo_product)
        self.assertEqual(bollo.tax_ids, tax, "il bollo segue l'imposta del compenso")
        self.assertEqual(move.l10n_it_stamp_duty, 2.0)
        self.assertEqual(move.amount_total, 102.0)

    def test_bollo_a_carico_proprio(self):
        """Senza riaddebito il bollo si dichiara ma non entra nel totale."""
        self._skip_if_oca_stamp()
        self.company.l10n_it_forfettario_bollo_charge = False
        move = self._invoice_form(100.0)
        self.assertFalse(move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.bollo_product),
            "il cliente non deve trovare la riga del bollo")
        self.assertEqual(move.amount_total, 100.0)
        self.assertEqual(move.l10n_it_stamp_duty, 2.0,
                         "il bollo va comunque dichiarato nella fattura elettronica")

    def test_bollo_a_carico_proprio_sotto_soglia(self):
        self.company.l10n_it_forfettario_bollo_charge = False
        move = self._invoice_form(50.0)
        self.assertEqual(move.l10n_it_stamp_duty, 0.0)

    def test_bollo_dichiarato_alla_conferma_senza_form(self):
        """Fatture create senza onchange (import, ordini): Dati Bollo alla conferma."""
        self._skip_if_oca_stamp()
        self.company.l10n_it_forfettario_bollo_charge = False
        move = self._create_invoice(500.0)
        self.assertEqual(move.l10n_it_stamp_duty, 2.0)
        self.assertEqual(move.amount_total, 500.0)

    def test_bollo_escluso_dal_compenso(self):
        move = self._invoice_form(100.0)
        self.assertEqual(
            move.l10n_it_forfettario_taxable_revenue, 100.0,
            "il bollo è un'anticipazione, non compenso")

    def test_bollo_lasciato_al_modulo_oca(self):
        """Con ``l10n_it_account_stamp`` installato il bollo non è affare nostro."""
        AccountMove = type(self.env['account.move'])
        with patch.object(AccountMove, '_forfettario_oca_stamp', return_value=True):
            move = self._invoice_form(100.0)
            self.assertFalse(
                move.invoice_line_ids.filtered(lambda l: l.product_id == self.bollo_product),
                "la riga del bollo la mette il modulo OCA, non due volte")
            if not self.oca_stamp:
                self.assertEqual(move.l10n_it_stamp_duty, 0.0)
                move.action_post()
                self.assertEqual(move.l10n_it_stamp_duty, 0.0,
                                 "nemmeno alla conferma si scrive il campo di un altro modulo")

    def test_riga_bollo_oca_esclusa_dal_compenso(self):
        """Il bollo del modulo OCA è un'anticipazione come il nostro."""
        if not self.oca_stamp:
            self.skipTest("richiede il modulo OCA l10n_it_account_stamp")
        stamp = self.env['product.product'].create({
            'name': 'Bollo OCA', 'type': 'service', 'list_price': 2.0,
            'l10n_it_account_stamp_is_stamp': True,
        })
        move = self._create_invoice(100.0, post=False)
        move.write({'invoice_line_ids': [(0, 0, {
            'product_id': stamp.id, 'name': 'Bollo', 'quantity': 1, 'price_unit': 2.0,
            'tax_ids': [(5, 0, 0)],
        })]})
        self.assertEqual(move.l10n_it_forfettario_taxable_revenue, 100.0)

    # --- rivalsa INPS ---------------------------------------------------

    def test_rivalsa_gestione_separata(self):
        self.company.l10n_it_forfettario_rivalsa_inps = True
        move = self._invoice_form(1000.0)
        rivalsa = move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.rivalsa_product)
        self.assertTrue(rivalsa)
        self.assertEqual(rivalsa.price_unit, 40.0)
        self.assertEqual(
            move.l10n_it_forfettario_taxable_revenue, 1040.0,
            "la rivalsa concorre al reddito, a differenza del bollo")

    def test_rivalsa_non_si_applica_ai_commercianti(self):
        self.company.write({
            'l10n_it_forfettario_rivalsa_inps': True,
            'l10n_it_forfettario_inps_type': 'commercianti',
        })
        move = self._invoice_form(1000.0)
        self.assertFalse(move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.rivalsa_product))

    def test_rivalsa_prima_del_bollo(self):
        """La rivalsa alza il totale su cui il bollo si misura."""
        self._skip_if_oca_stamp()
        self.company.l10n_it_forfettario_rivalsa_inps = True
        move = self._invoice_form(75.0)  # 75 < 77,47 ma 75 + 3 di rivalsa no
        self.assertTrue(move.invoice_line_ids.filtered(
            lambda l: l.product_id == self.rivalsa_product))
        self.assertTrue(
            move.invoice_line_ids.filtered(lambda l: l.product_id == self.bollo_product),
            "col 4% di rivalsa il documento supera la soglia del bollo")

    # --- compenso e dicitura --------------------------------------------

    def test_nota_di_credito_ha_compenso_negativo(self):
        move = self._create_invoice(
            500.0, move_type='out_refund', post=False)
        self.assertEqual(move.l10n_it_forfettario_taxable_revenue, -500.0)

    def test_dicitura_di_legge_in_narration(self):
        move = self._create_invoice(500.0, invoice_date=date(2026, 12, 31), post=False)
        self.assertIn('190/2014', move.narration or '',
                      "fino al 31/12/2026 vale il riferimento alla L. 190/2014")
        self.assertNotIn('117/2026', move.narration or '')

    def test_dicitura_testo_unico_dal_2027(self):
        """Conta la data del documento: dal 1° gennaio 2027 i nuovi Testi Unici."""
        move = self._create_invoice(500.0, invoice_date=date(2027, 1, 1), post=False)
        self.assertIn('art. 234', move.narration or '')
        self.assertIn('D.Lgs. 10/2026', move.narration or '')
        self.assertIn('bollo', move.narration or '')
        self.assertNotIn('190/2014', move.narration or '',
                         "il vecchio riferimento non deve restare accanto al nuovo")

    def test_dicitura_riallineata_alla_conferma(self):
        """Una bozza del 2026 confermata con data 2027 non conserva la L. 190/2014."""
        move = self._create_invoice(500.0, invoice_date=date(2026, 12, 31), post=False)
        move.invoice_date = date(2027, 1, 4)
        move.action_post()
        self.assertIn('117/2026', move.narration or '')
        self.assertNotIn('190/2014', move.narration or '')

    def test_dicitura_senza_note_vuote(self):
        """Il form manda narration=False: la dicitura non deve iniziare con «False»."""
        move = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner_a.id,
            'company_id': self.company.id,
            'invoice_date': date(2027, 1, 4),
            'narration': False,
        })
        self.assertNotIn('False', move.narration or '')
        self.assertIn('art. 234', move.narration or '')

    def test_dicitura_non_duplicata(self):
        """Se la dicitura c'è già, non viene aggiunta una seconda volta."""
        first = self._create_invoice(500.0, invoice_date=date(2026, 6, 1), post=False)
        second = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.partner_a.id,
            'company_id': self.company.id,
            'invoice_date': date(2026, 6, 1),
            'narration': first.narration,
        })
        self.assertEqual((second.narration or '').count('190/2014'), 1)

    def test_fattura_fornitore_senza_compenso(self):
        move = self._create_invoice(
            500.0, move_type='in_invoice', partner=self.partner_eu, post=False)
        self.assertEqual(move.l10n_it_forfettario_taxable_revenue, 0.0)

    # --- guardia sulle soglie -------------------------------------------

    def test_soglia_sotto_controllo(self):
        move = self._create_invoice(1000.0, post=False)
        self.assertEqual(move.l10n_it_forfettario_threshold_state, 'ok')
        self.assertFalse(move.l10n_it_forfettario_threshold_alert)

    def test_soglia_preallarme(self):
        self._create_invoice(77000.0)
        move = self._create_invoice(1000.0, post=False)
        self.assertEqual(move.l10n_it_forfettario_threshold_state, 'near')
        self.assertTrue(move.l10n_it_forfettario_threshold_message)

    def test_soglia_superata(self):
        self._create_invoice(84000.0)
        move = self._create_invoice(2000.0, post=False)
        self.assertEqual(move.l10n_it_forfettario_threshold_state, 'over')
        self.assertTrue(move.l10n_it_forfettario_threshold_alert)

    def test_soglia_uscita_immediata(self):
        self._create_invoice(99000.0)
        move = self._create_invoice(2000.0, post=False)
        self.assertEqual(move.l10n_it_forfettario_threshold_state, 'exit')

    def test_soglia_non_blocca_la_registrazione(self):
        self._create_invoice(99000.0)
        move = self._create_invoice(5000.0, post=False)
        move.action_post()
        self.assertEqual(move.state, 'posted', "la guardia avvisa, non blocca")

    def test_documento_corrente_non_contato_due_volte(self):
        move = self._create_invoice(1000.0)
        self.assertEqual(
            move.l10n_it_forfettario_year_invoiced, 1000.0,
            "il documento salvato non deve sommarsi a se stesso")
