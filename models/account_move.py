# -*- coding: utf-8 -*-

from datetime import date

from markupsafe import Markup

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

from .res_company import (
    FORFETTARIO_THRESHOLD,
    FORFETTARIO_THRESHOLD_EXIT,
    IVA_ORDINARIA,
    RIVALSA_INPS_RATE,
)

# Imposta di bollo: 2,00 € sui documenti non soggetti a IVA oltre 77,47 €
BOLLO_THRESHOLD = 77.47
BOLLO_AMOUNT = 2.00
# Dicitura di legge. Dal 1° gennaio 2027 il regime forfettario è disciplinato dal
# Testo Unico delle imposte sui redditi (D.Lgs. 117/2026, artt. 232-243) e, per
# l'IVA, dall'art. 157 del Testo Unico IVA (D.Lgs. 10/2026). Conta la data del
# documento, non quella di creazione o di invio allo SdI.
LEGAL_NOTE_TU_START = date(2027, 1, 1)
BOLLO_NOTE = "Imposta di bollo assolta sull'originale."
LEGAL_NOTE_L190 = (
    "Operazione effettuata ai sensi dell'art. 1, commi da 54 a 89, della Legge "
    "n. 190/2014 e successive modificazioni. Regime Forfettario.\n" + BOLLO_NOTE)
LEGAL_NOTE_TU = (
    "Operazione in regime forfettario, senza applicazione dell'IVA ai sensi "
    "dell'art. 234, comma 1, lett. a), del D.Lgs. 117/2026 e dell'art. 157 del "
    "D.Lgs. 10/2026. Compenso non soggetto a ritenuta d'acconto ai sensi "
    "dell'art. 235, comma 4, del D.Lgs. 117/2026.\n" + BOLLO_NOTE)
# Soglia di preallarme sul limite di ricavi (90% degli 85.000 €)
THRESHOLD_WARNING_RATIO = 0.90


class AccountMove(models.Model):
    _inherit = 'account.move'

    l10n_it_is_forfettario = fields.Boolean(
        related='company_id.l10n_it_is_forfettario'
    )

    l10n_it_forfettario_taxable_revenue = fields.Monetary(
        string="Compenso Forfettario",
        compute='_compute_l10n_it_forfettario_taxable_revenue',
        currency_field='company_currency_id',
        help="Imponibile del documento al netto della marca da bollo, con segno "
             "negativo per le note di credito. È la base usata dal Salvadanaio. "
             "L'eventuale rivalsa INPS è inclusa perché concorre al reddito."
    )

    l10n_it_forfettario_threshold_state = fields.Selection([
        ('ok', 'Sotto controllo'),
        ('near', 'In avvicinamento'),
        ('over', 'Soglia 85.000 € superata'),
        ('exit', 'Soglia 100.000 € superata'),
    ], string="Stato Soglia Regime", compute='_compute_l10n_it_forfettario_threshold')

    l10n_it_forfettario_threshold_message = fields.Char(
        string="Avviso Soglia", compute='_compute_l10n_it_forfettario_threshold',
        help="Testo semplice dell'avviso, usato anche nel popup di avvertimento.")

    l10n_it_forfettario_threshold_alert = fields.Html(
        string="Banner Soglia", compute='_compute_l10n_it_forfettario_threshold', sanitize=False,
        help="Versione formattata dell'avviso, mostrata come banner nel documento.")

    l10n_it_forfettario_year_invoiced = fields.Monetary(
        string="Fatturato Anno (incluso questo documento)",
        compute='_compute_l10n_it_forfettario_threshold',
        currency_field='company_currency_id')

    # --- Reverse charge sugli acquisti esteri --------------------------
    l10n_it_forfettario_set_aside_suggested = fields.Monetary(
        string="Da Accantonare per questa Fattura",
        compute='_compute_l10n_it_forfettario_set_aside_suggested',
        currency_field='company_currency_id',
        help="Parte del compenso da spostare sul salvadanaio fiscale: il compenso "
             "per la quota di imposta e contributi stimata sulle entrate dell'anno.")
    l10n_it_forfettario_salvadanaio_set = fields.Boolean(
        compute='_compute_l10n_it_forfettario_set_aside_suggested')
    l10n_it_forfettario_withholding_warning = fields.Boolean(
        compute='_compute_l10n_it_forfettario_withholding_warning')

    l10n_it_forfettario_rc_area = fields.Selection([
        ('domestic', 'Italia'),
        ('eu', 'Unione Europea'),
        ('extra', 'Extra-UE'),
    ], string="Area Fornitore", compute='_compute_l10n_it_forfettario_rc_area',
        store=True, index=True,
        help="Ricavata dal paese del fornitore: determina se l'acquisto è soggetto "
             "a integrazione IVA in Italia.")

    l10n_it_forfettario_rc_kind = fields.Selection([
        ('service', 'Servizi (art. 7-ter)'),
        ('goods', 'Beni'),
    ], string="Oggetto dell'Acquisto", compute='_compute_l10n_it_forfettario_rc_kind',
        store=True, readonly=False,
        help="I servizi resi da soggetti esteri sono sempre rilevanti in Italia. "
             "Per i beni le regole cambiano: intra-UE sotto i 10.000 € l'imposta resta "
             "al paese di origine, mentre le importazioni extra-UE si assolvono in dogana.")

    l10n_it_forfettario_reverse_charge = fields.Boolean(
        string="Soggetta a Reverse Charge",
        compute='_compute_l10n_it_forfettario_reverse_charge',
        store=True, readonly=False,
        help="Se attivo, l'IVA di questa fattura confluisce nella scadenza mensile "
             "di versamento. Il forfettario integra la fattura ma non detrae l'imposta.")

    l10n_it_forfettario_rc_vat_rate = fields.Float(
        string="Aliquota IVA da Integrare (%)",
        compute='_compute_l10n_it_forfettario_rc_vat_rate', store=True, readonly=False,
        help="Aliquota proposta alle righe del documento. Modificandola qui si "
             "riallineano tutte le righe; per operazioni miste si corregge poi "
             "la singola riga.")

    l10n_it_forfettario_rc_base = fields.Monetary(
        string="Imponibile da Integrare", compute='_compute_l10n_it_forfettario_rc_amounts',
        store=True, currency_field='company_currency_id',
        help="Imponibile della fattura convertito in valuta aziendale.")

    l10n_it_forfettario_rc_vat_amount = fields.Monetary(
        string="IVA da Versare", compute='_compute_l10n_it_forfettario_rc_amounts',
        store=True, currency_field='company_currency_id',
        help="Somma dell'imposta calcolata riga per riga.")

    l10n_it_forfettario_rc_mixed_rates = fields.Boolean(
        string="Aliquote Miste", compute='_compute_l10n_it_forfettario_rc_amounts',
        store=True,
        help="Vero quando le righe non hanno tutte la stessa aliquota.")

    l10n_it_forfettario_rc_deadline_id = fields.Many2one(
        'l10n_it_forfettario.tax.deadline', string="Scadenza IVA Reverse Charge",
        ondelete='set null', copy=False, readonly=True,
        help="Scadenza mensile in cui l'IVA di questa fattura è stata conteggiata.")

    l10n_it_forfettario_integration_doc_id = fields.Many2one(
        'l10n_it_forfettario.integration.doc', string="Documento di Integrazione",
        copy=False, readonly=True)

    @api.depends('move_type', 'state', 'invoice_date', 'l10n_it_forfettario_taxable_revenue')
    def _compute_l10n_it_forfettario_set_aside_suggested(self):
        for move in self:
            company = move.company_id
            move.l10n_it_forfettario_salvadanaio_set = bool(
                company.l10n_it_forfettario_salvadanaio_journal_id)
            if not move.l10n_it_is_forfettario or move.move_type != 'out_invoice':
                move.l10n_it_forfettario_set_aside_suggested = 0.0
                continue
            year = (move.invoice_date or fields.Date.context_today(move)).year
            move.l10n_it_forfettario_set_aside_suggested = round(
                max(0.0, move.l10n_it_forfettario_taxable_revenue)
                * company._l10n_it_forfettario_effective_rate(year), 2)

    @api.depends('move_type', 'invoice_line_ids.tax_ids')
    def _compute_l10n_it_forfettario_withholding_warning(self):
        """Il fornitore ha esposto una ritenuta d'acconto.

        Chi è in regime forfettario non è sostituto d'imposta: non trattiene e non
        versa ritenute, quindi una fattura ricevuta con ritenuta va pagata per
        intero (o fatta correggere).
        """
        for move in self:
            warning = False
            if move.l10n_it_is_forfettario and move.move_type in ('in_invoice', 'in_refund'):
                taxes = move.invoice_line_ids.tax_ids
                warning = any(
                    tax.amount < 0 or getattr(tax, 'l10n_it_withholding_type', False)
                    for tax in taxes)
            move.l10n_it_forfettario_withholding_warning = warning

    def _invoice_paid_hook(self):
        """All'incasso ricorda la quota da spostare sul conto delle tasse."""
        res = super()._invoice_paid_hook()
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        for move in self:
            company = move.company_id
            amount = move.l10n_it_forfettario_set_aside_suggested
            if (not todo or move.move_type != 'out_invoice' or not amount
                    or not company.l10n_it_forfettario_set_aside_reminder
                    or not company.l10n_it_forfettario_salvadanaio_journal_id):
                continue
            summary = _("Accantona sul salvadanaio")
            if move.activity_ids.filtered(
                    lambda a: a.activity_type_id == todo and a.summary == summary):
                continue
            user = move.invoice_user_id if move.invoice_user_id.active else self.env.user
            move.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=summary,
                note=_("Fattura incassata: sposta %(amount)s sul conto delle tasse "
                       "(pulsante «Accantona» della fattura o del Salvadanaio).") % {
                    'amount': formatLang(self.env, amount, currency_obj=company.currency_id)},
                user_id=(user or self.env.user).id,
            )
        return res

    def action_l10n_it_forfettario_set_aside(self):
        """Apre l'accantonamento con la quota di questa fattura già proposta."""
        self.ensure_one()
        company = self.company_id
        journal = company.l10n_it_forfettario_salvadanaio_journal_id
        if not journal:
            raise UserError(_(
                "Configura prima il registro del salvadanaio fiscale nelle "
                "impostazioni Forfettario."))
        source = self.env['account.journal'].search([
            ('company_id', '=', company.id),
            ('type', 'in', ('bank', 'cash')),
            ('id', '!=', journal.id),
        ], limit=1)
        return {
            'type': 'ir.actions.act_window',
            'name': _("Accantona sul Salvadanaio"),
            'res_model': 'l10n_it_forfettario.set.aside',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_company_id': company.id,
                'default_amount': self.l10n_it_forfettario_set_aside_suggested,
                'default_journal_source_id': source.id,
                'default_journal_dest_id': journal.id,
                'default_reference': _("Accantonamento imposte %s") % self.name,
            },
        }

    def action_l10n_it_forfettario_create_integration_doc(self):
        """Prepara il documento di integrazione della fattura estera."""
        self.ensure_one()
        if not self.l10n_it_forfettario_reverse_charge:
            raise UserError(_(
                "Questa fattura non è soggetta a reverse charge: non c'è nulla da integrare."))
        if self.l10n_it_forfettario_integration_doc_id:
            doc = self.l10n_it_forfettario_integration_doc_id
        else:
            doc = self.env['l10n_it_forfettario.integration.doc'].create({
                'company_id': self.company_id.id,
                'move_id': self.id,
                'date': self.invoice_date or fields.Date.context_today(self),
                'supplier_ref': self.ref or self.payment_reference,
            })
            self.l10n_it_forfettario_integration_doc_id = doc
        return {
            'type': 'ir.actions.act_window',
            'name': _("Documento di Integrazione"),
            'res_model': 'l10n_it_forfettario.integration.doc',
            'res_id': doc.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def _l10n_it_forfettario_eu_country_ids(self):
        europe = self.env.ref('base.europe', raise_if_not_found=False)
        return set(europe.country_ids.ids) if europe else set()

    @api.depends('partner_id.country_id', 'company_id.country_id', 'move_type')
    def _compute_l10n_it_forfettario_rc_area(self):
        eu_ids = self._l10n_it_forfettario_eu_country_ids()
        for move in self:
            country = move.partner_id.country_id
            home = move.company_id.country_id
            if move.move_type not in ('in_invoice', 'in_refund') or not country:
                # Senza paese del fornitore non si indovina: si resta sul nazionale
                move.l10n_it_forfettario_rc_area = 'domestic'
            elif home and country == home:
                move.l10n_it_forfettario_rc_area = 'domestic'
            elif country.id in eu_ids:
                move.l10n_it_forfettario_rc_area = 'eu'
            else:
                move.l10n_it_forfettario_rc_area = 'extra'

    @api.depends('l10n_it_forfettario_rc_area')
    def _compute_l10n_it_forfettario_rc_kind(self):
        for move in self:
            if move.l10n_it_forfettario_rc_area == 'domestic':
                move.l10n_it_forfettario_rc_kind = False
            elif not move.l10n_it_forfettario_rc_kind:
                move.l10n_it_forfettario_rc_kind = 'service'

    @api.depends('l10n_it_forfettario_rc_area', 'l10n_it_forfettario_rc_kind',
                 'l10n_it_is_forfettario', 'company_id.l10n_it_forfettario_reverse_charge')
    def _compute_l10n_it_forfettario_reverse_charge(self):
        """Proposta automatica del regime di integrazione.

        Si attiva sui soli servizi esteri (art. 7-ter), sempre rilevanti in
        Italia. I beni restano esclusi per difetto: intra-UE contano solo oltre
        i 10.000 € annui, extra-UE si assolvono in dogana. Il campo è
        modificabile a mano per i casi che il paese del fornitore non decide.
        """
        for move in self:
            move.l10n_it_forfettario_reverse_charge = bool(
                move.l10n_it_is_forfettario
                and move.company_id.l10n_it_forfettario_reverse_charge
                and move.l10n_it_forfettario_rc_area in ('eu', 'extra')
                and move.l10n_it_forfettario_rc_kind == 'service'
            )

    @api.depends('company_id.l10n_it_forfettario_rc_vat_rate', 'l10n_it_forfettario_rc_area')
    def _compute_l10n_it_forfettario_rc_vat_rate(self):
        for move in self:
            move.l10n_it_forfettario_rc_vat_rate = (
                move.company_id.l10n_it_forfettario_rc_vat_rate or IVA_ORDINARIA)

    def _l10n_it_forfettario_rc_convert(self, amount):
        """Converte un importo del documento in valuta aziendale."""
        self.ensure_one()
        company_currency = self.company_currency_id
        if self.currency_id and company_currency and self.currency_id != company_currency:
            amount = self.currency_id._convert(
                amount, company_currency, self.company_id,
                self.invoice_date or fields.Date.context_today(self))
        return -amount if self.move_type == 'in_refund' else amount

    @api.depends('amount_untaxed', 'currency_id', 'invoice_date', 'l10n_it_forfettario_rc_area',
                 'l10n_it_forfettario_reverse_charge',
                 'invoice_line_ids.l10n_it_forfettario_rc_vat_amount',
                 'invoice_line_ids.l10n_it_forfettario_rc_vat_rate')
    def _compute_l10n_it_forfettario_rc_amounts(self):
        """Imponibile del documento e imposta sommata dalle righe.

        L'imposta si calcola **riga per riga**: un unico documento può contenere
        operazioni ad aliquote diverse, e arrotondare sul totale darebbe un
        risultato differente da quello che il fornitore ha esposto.
        """
        for move in self:
            base = 0.0
            if move.l10n_it_forfettario_rc_area in ('eu', 'extra'):
                base = move._l10n_it_forfettario_rc_convert(move.amount_untaxed)
            move.l10n_it_forfettario_rc_base = round(base, 2)

            if not move.l10n_it_forfettario_reverse_charge:
                move.l10n_it_forfettario_rc_vat_amount = 0.0
                move.l10n_it_forfettario_rc_mixed_rates = False
                continue

            lines = move.invoice_line_ids
            move.l10n_it_forfettario_rc_vat_amount = round(
                sum(lines.mapped('l10n_it_forfettario_rc_vat_amount')), 2)
            rates = set(lines.mapped('l10n_it_forfettario_rc_vat_rate'))
            move.l10n_it_forfettario_rc_mixed_rates = len(rates) > 1

    @api.depends('invoice_line_ids.price_subtotal', 'invoice_line_ids.product_id', 'move_type')
    def _compute_l10n_it_forfettario_taxable_revenue(self):
        for move in self:
            if move.move_type not in ('out_invoice', 'out_refund'):
                move.l10n_it_forfettario_taxable_revenue = 0.0
                continue
            amount = sum(
                (move.invoice_line_ids - move._forfettario_bollo_lines()).mapped('price_subtotal'))
            sign = -1 if move.move_type == 'out_refund' else 1
            move.l10n_it_forfettario_taxable_revenue = sign * amount

    @api.depends('l10n_it_forfettario_taxable_revenue', 'invoice_date', 'company_id', 'state')
    def _compute_l10n_it_forfettario_threshold(self):
        """Confronta il fatturato dell'anno con i limiti di permanenza nel regime.

        Il controllo gira già in bozza: la decisione utile (emettere oggi o a
        gennaio) si prende prima di confermare la fattura.
        """
        for move in self:
            move.l10n_it_forfettario_threshold_state = 'ok'
            move.l10n_it_forfettario_threshold_message = False
            move.l10n_it_forfettario_threshold_alert = False
            move.l10n_it_forfettario_year_invoiced = 0.0

            if move.move_type not in ('out_invoice', 'out_refund') or not move.l10n_it_is_forfettario:
                continue

            reference_date = move.invoice_date or fields.Date.context_today(move)
            # _origin esclude i record non ancora salvati: un NewId in dominio esploderebbe
            others = move.company_id._l10n_it_forfettario_invoiced_revenue(
                reference_date.year, exclude_move_ids=move._origin.ids)
            total = round(others + move.l10n_it_forfettario_taxable_revenue, 2)
            move.l10n_it_forfettario_year_invoiced = total

            currency = move.company_currency_id
            formatted = formatLang(move.env, total, currency_obj=currency)

            if total >= FORFETTARIO_THRESHOLD_EXIT:
                move.l10n_it_forfettario_threshold_state = 'exit'
                move.l10n_it_forfettario_threshold_message = _(
                    "Con questo documento il fatturato %(anno)s raggiunge %(tot)s: superata la "
                    "soglia di 100.000 €, l'uscita dal regime forfettario è immediata.",
                    anno=reference_date.year, tot=formatted)
            elif total >= FORFETTARIO_THRESHOLD:
                move.l10n_it_forfettario_threshold_state = 'over'
                move.l10n_it_forfettario_threshold_message = _(
                    "Con questo documento il fatturato %(anno)s raggiunge %(tot)s: superata la "
                    "soglia di 85.000 €, dall'anno prossimo uscirai dal regime forfettario.",
                    anno=reference_date.year, tot=formatted)
            elif total >= FORFETTARIO_THRESHOLD * THRESHOLD_WARNING_RATIO:
                move.l10n_it_forfettario_threshold_state = 'near'
                move.l10n_it_forfettario_threshold_message = _(
                    "Con questo documento il fatturato %(anno)s raggiunge %(tot)s: mancano "
                    "%(res)s alla soglia degli 85.000 €.",
                    anno=reference_date.year, tot=formatted,
                    res=formatLang(move.env, FORFETTARIO_THRESHOLD - total, currency_obj=currency))

            if move.l10n_it_forfettario_threshold_state != 'ok':
                css = 'warning' if move.l10n_it_forfettario_threshold_state == 'near' else 'danger'
                move.l10n_it_forfettario_threshold_alert = Markup(
                    '<div class="alert alert-%s mb-0" role="alert">%s</div>'
                ) % (css, move.l10n_it_forfettario_threshold_message)

    @api.onchange('l10n_it_forfettario_rc_vat_rate')
    def _onchange_forfettario_rc_vat_rate(self):
        """Cambiare l'aliquota del documento riallinea tutte le righe.

        Senza questo, una riga che ha già un'aliquota resterebbe indietro: il
        calcolo di riga eredita dal documento solo quando è ancora a zero.
        """
        for move in self:
            if not move.l10n_it_forfettario_reverse_charge:
                continue
            for line in move.invoice_line_ids.filtered(
                    lambda l: l.display_type == 'product'):
                line.l10n_it_forfettario_rc_vat_rate = move.l10n_it_forfettario_rc_vat_rate

    # ------------------------------------------------------------------
    # Righe automatiche: rivalsa INPS e marca da bollo
    # ------------------------------------------------------------------

    @api.onchange('invoice_line_ids', 'company_id')
    def _onchange_forfettario_auto_lines(self):
        """Allinea le righe automatiche e avvisa se la soglia è a rischio.

        L'ordine conta: la rivalsa INPS concorre al totale del documento e va
        quindi calcolata prima della marca da bollo, che su quel totale si basa.
        """
        warning = False
        for move in self:
            if move.move_type not in ('out_invoice', 'out_refund') or not move.l10n_it_is_forfettario:
                continue

            move._forfettario_apply_rivalsa_inps()
            move._forfettario_apply_marca_da_bollo()

            if move.l10n_it_forfettario_threshold_state in ('over', 'exit') and not warning:
                warning = {
                    'title': _("Attenzione alla soglia del regime forfettario"),
                    'message': move.l10n_it_forfettario_threshold_message,
                }

        if warning:
            return {'warning': warning}

    def _forfettario_auto_line_taxes(self):
        """Imposta delle righe automatiche: la stessa delle righe di compenso.

        Lo SdI rifiuta le righe senza natura IVA, quindi rivalsa e bollo seguono
        l'imposta scelta dall'utente sul compenso (di norma N2.2). Se il compenso
        non ne ha, restano senza: il modulo non impone un codice.
        """
        self.ensure_one()
        rivalsa_product = self.env.ref(
            'l10n_it_forfettario.product_product_rivalsa_inps', raise_if_not_found=False)
        fee_lines = (self.invoice_line_ids - self._forfettario_bollo_lines()).filtered(
            lambda l: (not rivalsa_product or l.product_id != rivalsa_product) and l.tax_ids)
        return fee_lines[:1].tax_ids

    def _forfettario_apply_rivalsa_inps(self):
        """Aggiunge, aggiorna o rimuove la riga di rivalsa INPS 4%.

        Prevista solo per la Gestione Separata. A differenza del bollo, la
        rivalsa è compenso a tutti gli effetti e concorre al reddito imponibile.
        """
        self.ensure_one()
        rivalsa_product = self.env.ref(
            'l10n_it_forfettario.product_product_rivalsa_inps', raise_if_not_found=False)
        if not rivalsa_product:
            return

        rivalsa_line = self.invoice_line_ids.filtered(
            lambda l: l.product_id == rivalsa_product)
        company = self.company_id
        enabled = (
            company.l10n_it_forfettario_rivalsa_inps
            and company.l10n_it_forfettario_inps_type == 'gestione_separata'
        )
        if not enabled:
            if rivalsa_line:
                self.invoice_line_ids -= rivalsa_line
            return

        base = sum(
            line.price_subtotal
            for line in self.invoice_line_ids - self._forfettario_bollo_lines()
            if line.product_id != rivalsa_product
        )
        amount = round(base * RIVALSA_INPS_RATE / 100.0, 2)

        if amount <= 0:
            if rivalsa_line:
                self.invoice_line_ids -= rivalsa_line
            return

        taxes = self._forfettario_auto_line_taxes()
        if rivalsa_line:
            rivalsa_line.price_unit = amount
            rivalsa_line.quantity = 1
            if not rivalsa_line.tax_ids and taxes:
                rivalsa_line.tax_ids = taxes
        else:
            self.invoice_line_ids += self.env['account.move.line'].new({
                'move_id': self.id,
                'product_id': rivalsa_product.id,
                'name': rivalsa_product.name,
                'quantity': 1,
                'price_unit': amount,
                'tax_ids': [(6, 0, taxes.ids)],
            })

    @api.model
    def _forfettario_oca_stamp(self):
        """Vero se il bollo è gestito dal modulo OCA ``l10n_it_account_stamp``.

        Quel modulo rende calcolato il campo Dati Bollo e ha una sua riga di
        bollo: due automatismi sullo stesso documento si pesterebbero i piedi,
        quindi quando è installato questo modulo gli lascia il bollo.
        """
        return 'l10n_it_account_stamp_is_stamp_duty_applied' in self._fields

    def _forfettario_bollo_lines(self):
        """Righe di bollo del documento: la nostra e quelle del modulo OCA."""
        self.ensure_one()
        bollo_product = self.env.ref(
            'l10n_it_forfettario.product_product_marca_da_bollo', raise_if_not_found=False)
        oca = 'l10n_it_account_stamp_is_stamp' in self.env['product.template']._fields
        return self.invoice_line_ids.filtered(
            lambda l: (bollo_product and l.product_id == bollo_product)
            or (oca and l.product_id.l10n_it_account_stamp_is_stamp))

    def _forfettario_bollo_base(self):
        """Totale del documento su cui si misura il bollo: escluso il bollo stesso."""
        self.ensure_one()
        return sum((self.invoice_line_ids - self._forfettario_bollo_lines()).mapped('price_subtotal'))

    def _forfettario_apply_marca_da_bollo(self):
        """Gestisce la marca da bollo (2 €) oltre 77,47 €, la toglie sotto soglia.

        Il confronto usa il totale del documento escluso il bollo stesso, ma
        compresa l'eventuale rivalsa INPS. Oltre soglia il bollo viene sempre
        dichiarato nella fattura elettronica (Dati Bollo); la riga che lo
        addebita al cliente c'è solo se l'azienda ha scelto di riaddebitarlo.

        Con il modulo OCA ``l10n_it_account_stamp`` installato non fa nulla.
        """
        self.ensure_one()
        if self._forfettario_oca_stamp():
            return
        bollo_product = self.env.ref(
            'l10n_it_forfettario.product_product_marca_da_bollo', raise_if_not_found=False)
        if not bollo_product:
            return

        bollo_line = self.invoice_line_ids.filtered(lambda l: l.product_id == bollo_product)
        due = self._forfettario_bollo_base() > BOLLO_THRESHOLD
        charge = due and self.company_id.l10n_it_forfettario_bollo_charge

        if due:
            # DatiBollo of the e-invoice: without it the XML does not declare the stamp
            self.l10n_it_stamp_duty = BOLLO_AMOUNT
        elif self.l10n_it_stamp_duty == BOLLO_AMOUNT:
            self.l10n_it_stamp_duty = 0.0

        if charge:
            taxes = self._forfettario_auto_line_taxes()
            if bollo_line and not bollo_line.tax_ids and taxes:
                bollo_line.tax_ids = taxes
            if not bollo_line:
                self.invoice_line_ids += self.env['account.move.line'].new({
                    'move_id': self.id,
                    'product_id': bollo_product.id,
                    'name': bollo_product.name,
                    'quantity': 1,
                    'price_unit': BOLLO_AMOUNT,
                    'tax_ids': [(6, 0, taxes.ids)],
                })
        elif bollo_line:
            self.invoice_line_ids -= bollo_line

    @api.model
    def _l10n_it_forfettario_legal_note(self, invoice_date=None):
        """Dicitura di legge valida alla data del documento (oggi se manca)."""
        invoice_date = fields.Date.to_date(invoice_date) or fields.Date.context_today(self)
        return LEGAL_NOTE_TU if invoice_date >= LEGAL_NOTE_TU_START else LEGAL_NOTE_L190

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company_id = vals.get('company_id', self.env.company.id)
            company = self.env['res.company'].browse(company_id)
            if company.l10n_it_is_forfettario and vals.get('move_type') in ('out_invoice', 'out_refund'):
                # Add legal wording
                legal_note = self._l10n_it_forfettario_legal_note(vals.get('invoice_date'))
                # the form sends narration=False for an empty note
                existing_narration = vals.get('narration') or ''
                if legal_note not in existing_narration:
                    vals['narration'] = f"{existing_narration}\n\n{legal_note}".strip()
        return super().create(vals_list)

    def _post(self, soft=True):
        # A draft written in one year and dated (or confirmed) in the other keeps
        # the wording chosen at creation: align it to the final document date.
        for move in self:
            if not (move.company_id.l10n_it_is_forfettario and move.is_sale_document()):
                continue
            # Documents not built through the form (imports, sale orders) skip the
            # onchange: the stamp must still be declared in the e-invoice.
            if (not move._forfettario_oca_stamp() and not move.l10n_it_stamp_duty
                    and move._forfettario_bollo_base() > BOLLO_THRESHOLD):
                move.l10n_it_stamp_duty = BOLLO_AMOUNT
            legal_note = self._l10n_it_forfettario_legal_note(move.invoice_date)
            stale_note = LEGAL_NOTE_L190 if legal_note == LEGAL_NOTE_TU else LEGAL_NOTE_TU
            # str(): Markup.replace() would escape the apostrophes and match nothing
            narration = str(move.narration or '')
            if stale_note in narration:
                move.narration = Markup(narration.replace(stale_note, legal_note))
        return super()._post(soft=soft)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    l10n_it_forfettario_rc_vat_rate = fields.Float(
        string="Aliquota IVA da Integrare (%)",
        compute='_compute_l10n_it_forfettario_rc_vat_rate', store=True, readonly=False,
        help="Aliquota di questa riga. Proposta dal documento, si modifica quando "
             "la fattura estera contiene operazioni ad aliquote diverse.")

    l10n_it_forfettario_rc_vat_amount = fields.Monetary(
        string="IVA da Versare (riga)", compute='_compute_l10n_it_forfettario_rc_vat_amount',
        store=True, currency_field='company_currency_id')

    @api.depends('display_type', 'move_id.l10n_it_forfettario_reverse_charge',
                 'move_id.l10n_it_forfettario_rc_vat_rate')
    def _compute_l10n_it_forfettario_rc_vat_rate(self):
        """Aliquota della singola riga.

        Eredita dal documento finché non la si tocca a mano: è una proposta, non
        un vincolo (campo memorizzato con ``readonly=False``). Resta separata dal
        calcolo dell'imposta perché modificando l'aliquota a mano l'imposta deve
        ricalcolarsi; con un compute unico la riga manuale non si aggiornava.
        """
        for line in self:
            move = line.move_id
            if not move.l10n_it_forfettario_reverse_charge or line.display_type != 'product':
                line.l10n_it_forfettario_rc_vat_rate = 0.0
            elif not line.l10n_it_forfettario_rc_vat_rate:
                line.l10n_it_forfettario_rc_vat_rate = move.l10n_it_forfettario_rc_vat_rate

    @api.depends('price_subtotal', 'l10n_it_forfettario_rc_vat_rate', 'display_type',
                 'move_id.l10n_it_forfettario_reverse_charge',
                 'move_id.currency_id', 'move_id.invoice_date')
    def _compute_l10n_it_forfettario_rc_vat_amount(self):
        """Imposta della riga: imponibile convertito × aliquota di riga."""
        for line in self:
            move = line.move_id
            if not move.l10n_it_forfettario_reverse_charge or line.display_type != 'product':
                line.l10n_it_forfettario_rc_vat_amount = 0.0
                continue
            base = move._l10n_it_forfettario_rc_convert(line.price_subtotal)
            line.l10n_it_forfettario_rc_vat_amount = round(
                base * line.l10n_it_forfettario_rc_vat_rate / 100.0, 2)

    @api.onchange('product_id', 'company_id')
    def _onchange_forfettario_taxes(self):
        """
        Applica una logica per svuotare le tasse (IVA 0%) se in Regime Forfettario.
        La natura IVA in l10n_it_edi dovrebbe essere N2.2 (Non soggette - altri casi).
        """
        for line in self:
            if line.move_id.move_type in ('out_invoice', 'out_refund') and line.company_id.l10n_it_is_forfettario:
                # Cerca un'imposta allo 0% con natura N2.2 (o simile) definita dal l10n_it
                # Per ora svuotiamo le imposte per sicurezza (spesso il forfettario crea un'imposta 'IVA 0% N2.2')
                # line.tax_ids = [(5, 0, 0)]
                pass
