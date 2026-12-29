# -*- coding: utf-8 -*-

from datetime import date

from odoo.addons.l10n_it_forfettario.models.ravvedimento import fiscal_due_date
from odoo.tests import tagged

from .common import ForfettarioCommon


@tagged('post_install', '-at_install')
class TestReverseCharge(ForfettarioCommon):
    """IVA sugli acquisti esteri: classificazione, calcolo, scadenze."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.l10n_it_forfettario_reverse_charge = True
        cls.company.country_id = cls.env.ref('base.it')
        cls.Deadline = cls.env['l10n_it_forfettario.tax.deadline']

    def _bill(self, amount, partner, invoice_date=None, post=True):
        return self._create_invoice(
            amount, invoice_date=invoice_date or date(self.year, 3, 10),
            move_type='in_invoice', partner=partner, post=post)

    # --- classificazione -------------------------------------------------

    def test_area_fornitore_ue(self):
        bill = self._bill(100.0, self.partner_eu, post=False)
        self.assertEqual(bill.l10n_it_forfettario_rc_area, 'eu')

    def test_area_fornitore_extra_ue(self):
        bill = self._bill(100.0, self.partner_extra, post=False)
        self.assertEqual(bill.l10n_it_forfettario_rc_area, 'extra')

    def test_fornitore_senza_paese_resta_nazionale(self):
        partner = self.env['res.partner'].create({'name': 'Fornitore ignoto'})
        bill = self._bill(100.0, partner, post=False)
        self.assertEqual(bill.l10n_it_forfettario_rc_area, 'domestic')
        self.assertFalse(bill.l10n_it_forfettario_reverse_charge)

    def test_servizi_esteri_flaggati_in_automatico(self):
        bill = self._bill(100.0, self.partner_eu, post=False)
        self.assertEqual(bill.l10n_it_forfettario_rc_kind, 'service')
        self.assertTrue(bill.l10n_it_forfettario_reverse_charge)

    def test_beni_non_flaggati_in_automatico(self):
        """Sui beni le regole divergono: la spunta la mette l'utente."""
        bill = self._bill(100.0, self.partner_eu, post=False)
        bill.l10n_it_forfettario_rc_kind = 'goods'
        self.assertFalse(bill.l10n_it_forfettario_reverse_charge)

    def test_funzione_disattivata_non_flagga_nulla(self):
        self.company.l10n_it_forfettario_reverse_charge = False
        bill = self._bill(100.0, self.partner_eu, post=False)
        self.assertFalse(bill.l10n_it_forfettario_reverse_charge)

    # --- importi ---------------------------------------------------------

    def test_iva_da_versare(self):
        bill = self._bill(100.0, self.partner_eu, post=False)
        self.assertEqual(bill.l10n_it_forfettario_rc_base, 100.0)
        self.assertEqual(bill.l10n_it_forfettario_rc_vat_amount, 22.0)

    def test_aliquota_modificabile_per_documento(self):
        bill = self._bill(100.0, self.partner_eu, post=False)
        bill.l10n_it_forfettario_rc_vat_rate = 10.0
        self.assertEqual(bill.l10n_it_forfettario_rc_vat_amount, 10.0)

    def test_flag_disattivo_azzera_l_imposta(self):
        bill = self._bill(100.0, self.partner_eu, post=False)
        bill.l10n_it_forfettario_reverse_charge = False
        self.assertEqual(bill.l10n_it_forfettario_rc_vat_amount, 0.0)

    def test_fattura_nazionale_senza_imposta(self):
        bill = self._bill(100.0, self.partner_a, post=False)
        self.assertEqual(bill.l10n_it_forfettario_rc_base, 0.0)
        self.assertEqual(bill.l10n_it_forfettario_rc_vat_amount, 0.0)

    # --- scadenze --------------------------------------------------------

    def test_scadenza_mensile_al_16_del_mese_dopo(self):
        self._bill(100.0, self.partner_eu, invoice_date=date(self.year, 3, 10))
        deadlines = self.Deadline._generate_reverse_charge(self.company, self.year)
        self.assertEqual(len(deadlines), 1)
        self.assertEqual(deadlines.date_due, fiscal_due_date(date(self.year, 4, 16)))
        self.assertEqual(deadlines.amount, 22.0)
        self.assertEqual(deadlines.tax_type, 'iva_reverse_charge')

    def test_dicembre_scade_a_gennaio(self):
        self._bill(100.0, self.partner_eu, invoice_date=date(self.year, 12, 5))
        deadlines = self.Deadline._generate_reverse_charge(self.company, self.year)
        self.assertEqual(deadlines.date_due, fiscal_due_date(date(self.year + 1, 1, 16)))

    def test_un_solo_record_per_mese(self):
        self._bill(100.0, self.partner_eu, invoice_date=date(self.year, 3, 5))
        self._bill(200.0, self.partner_extra, invoice_date=date(self.year, 3, 25))
        deadlines = self.Deadline._generate_reverse_charge(self.company, self.year)
        self.assertEqual(len(deadlines), 1)
        self.assertEqual(deadlines.amount, 66.0)
        self.assertEqual(len(deadlines.rc_move_ids), 2,
                         "la scadenza elenca le fatture che la compongono")

    def test_rigenerazione_non_duplica(self):
        self._bill(100.0, self.partner_eu, invoice_date=date(self.year, 3, 10))
        self.Deadline._generate_reverse_charge(self.company, self.year)
        self.Deadline._generate_reverse_charge(self.company, self.year)
        found = self.Deadline.search([
            ('company_id', '=', self.company.id),
            ('tax_type', '=', 'iva_reverse_charge'),
        ])
        self.assertEqual(len(found), 1)

    def test_i_due_generatori_non_si_cancellano(self):
        """Invariante: imposte e IVA hanno generatori separati e indipendenti."""
        self._bill(100.0, self.partner_eu, invoice_date=date(self.year, 3, 10))
        self.Deadline._generate_reverse_charge(self.company, self.year)
        self.Deadline._generate_for_year(self.company, self.year, revenue=30000.0)

        rc = self.Deadline.search([
            ('company_id', '=', self.company.id),
            ('tax_type', '=', 'iva_reverse_charge'),
        ])
        self.assertEqual(len(rc), 1, "generare le imposte non tocca le scadenze IVA")

        self.Deadline._generate_reverse_charge(self.company, self.year)
        imposte = self.Deadline.search([
            ('company_id', '=', self.company.id),
            ('tax_type', '=', 'imposta_saldo'),
        ])
        self.assertEqual(len(imposte), 1, "e viceversa")

    def test_scadenza_pagata_sopravvive_alla_rigenerazione(self):
        self._bill(100.0, self.partner_eu, invoice_date=date(self.year, 3, 10))
        deadline = self.Deadline._generate_reverse_charge(self.company, self.year)
        deadline.action_mark_paid()
        self.Deadline._generate_reverse_charge(self.company, self.year)
        self.assertTrue(deadline.exists(), "le scadenze pagate non si toccano")

    # --- soglia beni intra-UE --------------------------------------------

    def test_cumulato_beni_intra_ue(self):
        bill = self._bill(12000.0, self.partner_eu, post=False)
        bill.l10n_it_forfettario_rc_kind = 'goods'
        bill.action_post()
        self.assertEqual(
            self.company._l10n_it_forfettario_intra_eu_goods(self.year), 12000.0,
            "i beni si contano anche senza flag di reverse charge")

    def test_beni_extra_ue_fuori_dal_cumulato(self):
        bill = self._bill(12000.0, self.partner_extra, post=False)
        bill.l10n_it_forfettario_rc_kind = 'goods'
        bill.action_post()
        self.assertEqual(
            self.company._l10n_it_forfettario_intra_eu_goods(self.year), 0.0,
            "la soglia dei 10.000 € riguarda i soli acquisti intra-UE")
