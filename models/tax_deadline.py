# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.misc import format_date

from .ravvedimento import fiscal_due_date

# Percentuali e date standard degli acconti (indicative, da verificare ogni anno)
IMPOSTA_ACCONTO_MIN = 51.65        # sotto questa imposta non è dovuto acconto
IMPOSTA_ACCONTO_UNICA_MAX = 257.52  # sotto questa soglia l'acconto è in unica rata
# Quota (prima rata, seconda rata) per ripartizione scelta in azienda: forfettari
# e soggetti ISA versano due rate uguali (art. 58 DL 124/2019), gli altri 40% / 60%
IMPOSTA_ACCONTO_SPLIT = {
    '50_50': (0.50, 0.50),
    '40_60': (0.40, 0.60),
}
INPS_ACCONTO_PERC = 0.80           # Gestione Separata: acconto = 80% del dovuto
INPS_ACCONTO_PERC_COMMERCIANTI = 1.0  # Artigiani e Commercianti: 100% dell'eccedenza
# IVA in reverse charge: versamento entro il 16 del mese successivo all'operazione
IVA_RC_DUE_DAY = 16
# Imposta di bollo sulle fatture elettroniche: scadenza di ciascun trimestre
# (mese, giorno; il quarto trimestre si versa a fine febbraio dell'anno dopo)
BOLLO_DUE = {1: (5, 31), 2: (9, 30), 3: (11, 30)}
# Sotto questa cifra il primo trimestre si può versare col secondo, e i primi
# due col terzo (art. 6 DM 17/6/2014)
BOLLO_DEFER_MAX = 5000.0
# Tipi che il generatore annuale non crea e che quindi non occupano un suo posto
EXTRA_TYPES = ('iva_reverse_charge', 'bollo', 'ravvedimento', 'interessi', 'other')
# Finestra entro cui si cercano i movimenti bancari compatibili con una scadenza
MATCH_WINDOW_DAYS = 45


class TaxDeadline(models.Model):
    _name = 'l10n_it_forfettario.tax.deadline'
    _description = 'Scadenza Fiscale Forfettario'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_due asc, id asc'

    name = fields.Char(string="Descrizione", required=True, tracking=True)
    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')

    year = fields.Integer(
        string="Anno di Competenza", required=True, index=True,
        default=lambda self: date.today().year,
        help="Anno d'imposta cui la scadenza si riferisce (non l'anno di pagamento).")

    tax_type = fields.Selection([
        ('imposta_saldo', 'Saldo Imposta Sostitutiva'),
        ('imposta_acconto_1', 'Primo Acconto Imposta Sostitutiva'),
        ('imposta_acconto_2', 'Secondo Acconto Imposta Sostitutiva'),
        ('inps_saldo', 'Saldo INPS'),
        ('inps_acconto_1', 'Primo Acconto INPS'),
        ('inps_acconto_2', 'Secondo Acconto INPS'),
        ('inps_fisso', 'Rata Fissa INPS (Artigiani e Commercianti)'),
        ('diritto_camerale', 'Diritto Camerale'),
        ('iva_reverse_charge', 'IVA Reverse Charge Acquisti Esteri'),
        ('bollo', 'Imposta di Bollo Fatture Elettroniche'),
        ('ravvedimento', 'Ravvedimento (Sanzioni e Interessi)'),
        ('interessi', 'Interessi di Rateazione'),
        ('other', 'Altro'),
    ], string="Tipo", required=True, default='other', index=True)

    date_due = fields.Date(string="Scadenza", required=True, index=True,
                           default=fields.Date.context_today, tracking=True)
    user_id = fields.Many2one(
        'res.users', string="Responsabile", default=lambda self: self.env.user,
        help="Persona a cui vengono assegnati i promemoria di questa scadenza.")
    amount = fields.Monetary(string="Importo Dovuto", required=True, tracking=True)
    amount_paid = fields.Monetary(string="Importo Versato")
    amount_residual = fields.Monetary(
        string="Residuo", compute='_compute_amount_residual', store=True)

    state = fields.Selection([
        ('draft', 'Bozza'),
        ('confirmed', 'Da Pagare'),
        ('paid', 'Pagata'),
        ('cancelled', 'Annullata'),
    ], string="Stato", default='confirmed', required=True, index=True, tracking=True)

    payment_date = fields.Date(string="Data Versamento")
    payment_ref = fields.Char(string="Riferimento F24")
    f24_id = fields.Many2one(
        'l10n_it_forfettario.f24', string="F24", ondelete='set null', index=True,
        domain="[('company_id', '=', company_id)]",
        help="Il modello F24 con cui questa scadenza è stata versata, con la sua quietanza.")
    move_id = fields.Many2one(
        'account.move', string="Registrazione Contabile",
        help="Eventuale registrazione contabile del versamento (es. F24).")
    rc_move_ids = fields.One2many(
        'account.move', 'l10n_it_forfettario_rc_deadline_id',
        string="Fatture Integrate", readonly=True,
        help="Fatture estere la cui IVA confluisce in questa scadenza.")
    note = fields.Text(string="Note")
    auto_generated = fields.Boolean(
        string="Generata Automaticamente",
        help="Le scadenze generate automaticamente vengono ricalcolate ad ogni "
             "rigenerazione dello scadenziario, purché non siano già pagate.")

    is_overdue = fields.Boolean(string="Scaduta", compute='_compute_is_overdue', search='_search_is_overdue')
    days_to_due = fields.Integer(string="Giorni alla Scadenza", compute='_compute_is_overdue')

    reminder_first_sent = fields.Boolean(string="Primo Promemoria Inviato", copy=False, readonly=True)
    reminder_second_sent = fields.Boolean(string="Secondo Promemoria Inviato", copy=False, readonly=True)
    reminder_overdue_sent = fields.Boolean(string="Promemoria Scaduta Inviato", copy=False, readonly=True)

    @api.depends('amount', 'amount_paid')
    def _compute_amount_residual(self):
        for deadline in self:
            deadline.amount_residual = max(0.0, deadline.amount - deadline.amount_paid)

    @api.depends('date_due', 'state')
    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for deadline in self:
            deadline.days_to_due = (deadline.date_due - today).days if deadline.date_due else 0
            deadline.is_overdue = bool(
                deadline.date_due
                and deadline.date_due < today
                and deadline.state == 'confirmed'
            )

    def _search_is_overdue(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(_("Filtro non supportato sul campo Scaduta."))
        today = fields.Date.context_today(self)
        overdue_domain = ['&', ('date_due', '<', today), ('state', '=', 'confirmed')]
        positive = (operator == '=') == value
        if positive:
            return overdue_domain
        return ['!'] + overdue_domain

    def write(self, vals):
        # Spostare la scadenza o riaprirla rimette in gioco i promemoria
        if 'date_due' in vals or vals.get('state') in ('draft', 'confirmed'):
            vals = dict(vals, reminder_first_sent=False, reminder_second_sent=False,
                        reminder_overdue_sent=False)
        return super().write(vals)

    # ------------------------------------------------------------------
    # Promemoria automatici
    # ------------------------------------------------------------------

    def _schedule_reminder(self, summary):
        """Crea un'attività di promemoria sulla scadenza."""
        self.ensure_one()
        self.activity_schedule(
            'mail.mail_activity_data_todo',
            date_deadline=self.date_due,
            summary=summary,
            note=_("Importo residuo: %(amount)s. Scadenza del %(date)s.",
                   amount=self.amount_residual, date=self.date_due),
            user_id=(self.user_id or self.env.user).id,
        )

    @api.model
    def _cron_deadline_reminder(self):
        """Promemoria sulle scadenze in arrivo e su quelle già scadute.

        I giorni di preavviso sono configurabili per azienda; i flag
        ``reminder_*_sent`` evitano duplicati se il cron gira più volte.
        """
        today = fields.Date.context_today(self)
        deadlines = self.search([
            ('state', '=', 'confirmed'),
            ('company_id.l10n_it_is_forfettario', '=', True),
        ])
        for deadline in deadlines:
            company = deadline.company_id
            days = (deadline.date_due - today).days
            first = company.l10n_it_forfettario_reminder_days_first
            second = company.l10n_it_forfettario_reminder_days_second

            if days < 0:
                if not deadline.reminder_overdue_sent:
                    deadline._schedule_reminder(
                        _("Scadenza fiscale non pagata: %s") % deadline.name)
                    deadline.reminder_overdue_sent = True
                continue

            if second and days <= second and not deadline.reminder_second_sent:
                deadline._schedule_reminder(
                    _("Scadenza fiscale tra %(days)s giorni: %(name)s",
                      days=days, name=deadline.name))
                # Se la scadenza è stata creata a ridosso, il primo avviso non ha più senso
                deadline.write({'reminder_first_sent': True, 'reminder_second_sent': True})
            elif first and days <= first and not deadline.reminder_first_sent:
                deadline._schedule_reminder(
                    _("Scadenza fiscale tra %(days)s giorni: %(name)s",
                      days=days, name=deadline.name))
                deadline.reminder_first_sent = True

    # ------------------------------------------------------------------
    # Azioni
    # ------------------------------------------------------------------

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_mark_paid(self):
        for deadline in self:
            deadline.write({
                'state': 'paid',
                'amount_paid': deadline.amount,
                'payment_date': deadline.payment_date or fields.Date.context_today(self),
            })

    def _find_candidate_payments(self):
        """Movimenti di banca o cassa compatibili con questa scadenza.

        Si cercano uscite di importo non superiore al dovuto, in una finestra
        attorno alla data di scadenza, escludendo quelle già collegate a
        un'altra scadenza. È un suggerimento: la scelta resta all'utente.
        """
        self.ensure_one()
        journals = self.env['account.journal'].search([
            ('company_id', '=', self.company_id.id),
            ('type', 'in', ('bank', 'cash')),
        ])
        accounts = journals.mapped('default_account_id')
        if not accounts or not self.date_due:
            return self.env['account.move.line']

        already_used = self.search([
            ('company_id', '=', self.company_id.id),
            ('move_id', '!=', False),
            ('id', '!=', self.id),
        ]).mapped('move_id')

        return self.env['account.move.line'].search([
            ('company_id', '=', self.company_id.id),
            ('account_id', 'in', accounts.ids),
            ('parent_state', '=', 'posted'),
            ('credit', '>', 0.0),  # uscita di denaro
            ('date', '>=', self.date_due - timedelta(days=MATCH_WINDOW_DAYS)),
            ('date', '<=', self.date_due + timedelta(days=MATCH_WINDOW_DAYS)),
            ('move_id', 'not in', already_used.ids),
        ], limit=50)

    def action_register_payment(self):
        """Apre il wizard di abbinamento con un movimento bancario."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Registra Versamento"),
            'res_model': 'l10n_it_forfettario.deadline.payment',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_deadline_id': self.id,
                'default_amount': self.amount_residual,
                'default_payment_date': self.date_due,
            },
        }

    def action_ravvedimento(self):
        """Apre il calcolo di sanzione ridotta e interessi per un versamento tardivo."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Ravvedimento Operoso"),
            'res_model': 'l10n_it_forfettario.ravvedimento',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_deadline_id': self.id},
        }

    def action_instalment_plan(self):
        """Apre la rateazione di saldo e primo acconto."""
        return {
            'type': 'ir.actions.act_window',
            'name': _("Rateizza"),
            'res_model': 'l10n_it_forfettario.instalment.plan',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_model': self._name, 'active_ids': self.ids},
        }

    @api.ondelete(at_uninstall=False)
    def _unlink_except_paid(self):
        """Un versamento registrato è storia: si annulla, non si cancella."""
        if any(d.state == 'paid' or d.amount_paid for d in self):
            raise UserError(_(
                "Una scadenza con versamenti registrati non si può eliminare. "
                "Riportala in bozza e azzera il versato, oppure annullala."))

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    # ------------------------------------------------------------------
    # Generazione automatica dello scadenziario
    # ------------------------------------------------------------------

    @api.model
    def _prepare_deadline_vals(self, company, year, tax_type, date_due, amount, name, note=False):
        # Il termine di legge che cade di sabato o in un festivo slitta
        date_due = fiscal_due_date(date_due)
        return {
            'name': name,
            'company_id': company.id,
            'year': year,
            'tax_type': tax_type,
            'date_due': date_due,
            'amount': round(amount, 2),
            'state': 'confirmed',
            'auto_generated': True,
            'note': note,
        }

    def _acconti_versati(self, company, year, tax_types):
        """Acconti già dovuti o versati per l'anno ``year``.

        Sono le scadenze di acconto registrate sull'anno di competenza
        precedente, automatiche o manuali: per quelle pagate vale l'importo
        versato (un acconto ricalcolato al ribasso riduce di meno il saldo),
        per quelle aperte l'importo dovuto.
        """
        acconti = self.search([
            ('company_id', '=', company.id),
            ('year', '=', year - 1),
            ('tax_type', 'in', tax_types),
            ('state', '!=', 'cancelled'),
        ])
        return sum(
            (d.amount_paid or d.amount) if d.state == 'paid' else d.amount
            for d in acconti)

    @api.model
    def _saldo_e_acconti(self, dovuto, versati, acconti):
        """Saldo al netto degli acconti, con l'eventuale credito sugli acconti nuovi.

        Se gli acconti versati superano il dovuto ne esce un credito, che si
        compensa sulle rate di acconto dell'anno dopo, a partire dalla prima.
        Ritorna ``(saldo, acconti_ridotti, credito_compensato)``.
        """
        saldo = round(dovuto - versati, 2)
        if saldo >= 0:
            return saldo, list(acconti), 0.0
        credit = -saldo
        used = 0.0
        reduced = []
        for amount in acconti:
            cut = min(amount, credit - used)
            used += cut
            reduced.append(round(amount - cut, 2))
        return 0.0, reduced, round(used, 2)

    @api.model
    def _generate_for_year(self, company, year, revenue=None, acconto_revenue=None):
        """(Ri)genera le scadenze fiscali stimate per l'anno di competenza.

        Le scadenze già pagate o create a mano non vengono toccate: si
        eliminano e si ricreano solo quelle automatiche ancora aperte.

        ``acconto_revenue`` attiva il **metodo previsionale**: gli acconti per
        l'anno successivo si calcolano su quel fatturato stimato invece che sul
        consuntivo dell'anno di competenza (metodo storico, default).
        """
        company.ensure_one()
        if revenue is None:
            revenue = company._l10n_it_forfettario_cashed_revenue(year)

        deduction = company._l10n_it_forfettario_deduction_amount(year)
        taxes = company._l10n_it_forfettario_compute_taxes(
            revenue, inps_deductible=deduction, year=year)
        # Gli acconti per l'anno dopo usano i parametri INPS di quell'anno
        if acconto_revenue is None:
            acconto_taxes = company._l10n_it_forfettario_compute_taxes(
                revenue, inps_deductible=deduction, year=year + 1)
            # Metodo storico: l'acconto d'imposta è l'imposta dell'anno di competenza
            acconto_taxes['imposta'] = taxes['imposta']
            note_acconto = False
        else:
            acconto_taxes = company._l10n_it_forfettario_compute_taxes(
                acconto_revenue, year=year + 1)
            note_acconto = _(
                "Acconti calcolati col metodo previsionale su un fatturato stimato di "
                "%(rev)s € per il %(y)s. Versare meno del dovuto espone a sanzioni: "
                "confrontare la stima con il commercialista prima della scadenza."
            ) % {'rev': acconto_taxes['revenue'], 'y': year + 1}

        # Le scadenze IVA hanno un generatore proprio: qui non si toccano
        self.search([
            ('company_id', '=', company.id),
            ('year', '=', year),
            ('auto_generated', '=', True),
            ('state', 'in', ('draft', 'confirmed')),
            ('tax_type', 'not in', EXTRA_TYPES),
        ]).unlink()

        vals_list = []
        note_stima = _("Importo stimato su un imponibile di %(base)s € "
                       "(fatturato considerato: %(rev)s €). Verificare le scadenze "
                       "effettive con il proprio commercialista.") % {
            'base': taxes['taxable'], 'rev': taxes['revenue']}
        # Gli acconti possono poggiare su una base diversa dal saldo (metodo previsionale)
        note_acc = note_acconto or note_stima

        def note_saldo(dovuto, versati):
            if not versati:
                return note_stima
            return _("Dovuto per l'anno %(due)s €, al netto di %(paid)s € di acconti. ") % {
                'due': round(dovuto, 2), 'paid': round(versati, 2)} + note_stima

        def note_credito(credit):
            if not credit:
                return note_acc
            return _("Ridotto di %(c)s € per il credito del saldo %(y)s. ") % {
                'c': credit, 'y': year} + note_acc

        # --- Imposta sostitutiva: saldo anno N + acconti per l'anno N+1 ---
        imposta = taxes['imposta']
        imposta_acc = acconto_taxes['imposta']
        quota_prima, quota_seconda = IMPOSTA_ACCONTO_SPLIT[
            company.l10n_it_forfettario_acconto_split or '50_50']
        if imposta_acc < IMPOSTA_ACCONTO_MIN:
            rate_imposta = []
        elif imposta_acc < IMPOSTA_ACCONTO_UNICA_MAX:
            rate_imposta = [imposta_acc]
        else:
            rate_imposta = [imposta_acc * quota_prima, imposta_acc * quota_seconda]
        versati = self._acconti_versati(
            company, year, ('imposta_acconto_1', 'imposta_acconto_2'))
        saldo, rate_imposta, credit = self._saldo_e_acconti(imposta, versati, rate_imposta)
        if saldo > 0:
            vals_list.append(self._prepare_deadline_vals(
                company, year, 'imposta_saldo', date(year + 1, 6, 30), saldo,
                _("Saldo Imposta Sostitutiva %s") % year, note_saldo(imposta, versati)))
        if len(rate_imposta) == 1:
            if rate_imposta[0] > 0:
                vals_list.append(self._prepare_deadline_vals(
                    company, year, 'imposta_acconto_2', date(year + 1, 11, 30),
                    rate_imposta[0],
                    _("Acconto Imposta Sostitutiva %s (unica rata)") % (year + 1),
                    note_credito(credit)))
        elif rate_imposta:
            if rate_imposta[0] > 0:
                vals_list.append(self._prepare_deadline_vals(
                    company, year, 'imposta_acconto_1', date(year + 1, 6, 30),
                    rate_imposta[0],
                    _("Primo Acconto Imposta Sostitutiva %(y)s (%(p)s%%)") % {
                        'y': year + 1, 'p': round(quota_prima * 100)},
                    note_credito(credit)))
            if rate_imposta[1] > 0:
                vals_list.append(self._prepare_deadline_vals(
                    company, year, 'imposta_acconto_2', date(year + 1, 11, 30),
                    rate_imposta[1],
                    _("Secondo Acconto Imposta Sostitutiva %(y)s (%(p)s%%)") % {
                        'y': year + 1, 'p': round(quota_seconda * 100)},
                    note_credito(credit)))

        # --- Contributi INPS ---
        commercianti = company.l10n_it_forfettario_inps_type == 'commercianti'
        if commercianti:
            # Quota fissa: 4 rate trimestrali entro l'anno di competenza
            fixed = taxes['inps_fixed']
            if fixed > 0:
                rate_dates = [
                    date(year, 5, 16), date(year, 8, 20),
                    date(year, 11, 16), date(year + 1, 2, 16),
                ]
                for idx, due in enumerate(rate_dates, start=1):
                    vals_list.append(self._prepare_deadline_vals(
                        company, year, 'inps_fisso', due, fixed / 4.0,
                        _("Rata %(n)s/4 Quota Fissa INPS %(y)s") % {'n': idx, 'y': year},
                        note_stima))
            # Quota variabile sull'eccedenza del minimale: saldo + acconti
            inps_dovuto = taxes['inps_variable']
            inps_acc = acconto_taxes['inps_variable'] * INPS_ACCONTO_PERC_COMMERCIANTI
            labels = (_("Saldo INPS Eccedenza Minimale %s") % year,
                      _("Primo Acconto INPS %s") % (year + 1),
                      _("Secondo Acconto INPS %s") % (year + 1))
        else:
            inps_dovuto = taxes['inps']
            inps_acc = acconto_taxes['inps'] * INPS_ACCONTO_PERC
            labels = (_("Saldo Contributi Gestione Separata %s") % year,
                      _("Primo Acconto Gestione Separata %s (40%% del dovuto)") % (year + 1),
                      _("Secondo Acconto Gestione Separata %s (40%% del dovuto)") % (year + 1))
        versati = self._acconti_versati(
            company, year, ('inps_acconto_1', 'inps_acconto_2'))
        rate_inps = [inps_acc / 2.0, inps_acc / 2.0] if inps_acc > 0 else []
        saldo, rate_inps, credit = self._saldo_e_acconti(inps_dovuto, versati, rate_inps)
        if saldo > 0:
            vals_list.append(self._prepare_deadline_vals(
                company, year, 'inps_saldo', date(year + 1, 6, 30), saldo,
                labels[0], note_saldo(inps_dovuto, versati)))
        for amount, tax_type, due, label in zip(
                rate_inps, ('inps_acconto_1', 'inps_acconto_2'),
                (date(year + 1, 6, 30), date(year + 1, 11, 30)), labels[1:]):
            if amount > 0:
                vals_list.append(self._prepare_deadline_vals(
                    company, year, tax_type, due, amount, label, note_credito(credit)))

        # --- Diritto camerale ---
        if company.l10n_it_forfettario_diritto_camerale > 0:
            vals_list.append(self._prepare_deadline_vals(
                company, year, 'diritto_camerale', date(year + 1, 6, 30),
                company.l10n_it_forfettario_diritto_camerale,
                _("Diritto Camerale %s") % (year + 1),
                _("Importo configurato nelle impostazioni Forfettario.")))

        # Le scadenze sopravvissute alla pulizia (pagate, manuali, annullate)
        # occupano già il loro posto: ricrearle le raddoppierebbe.
        kept = {}
        for deadline in self.search([
            ('company_id', '=', company.id),
            ('year', '=', year),
            ('tax_type', 'not in', EXTRA_TYPES),
        ]):
            kept[deadline.tax_type] = kept.get(deadline.tax_type, 0) + 1
        fresh = []
        for vals in sorted(vals_list, key=lambda v: v['date_due']):
            if kept.get(vals['tax_type']):
                kept[vals['tax_type']] -= 1
                continue
            fresh.append(vals)
        return self.create(fresh) if fresh else self.browse()

    # ------------------------------------------------------------------
    # IVA in reverse charge sugli acquisti esteri
    # ------------------------------------------------------------------

    @api.model
    def _generate_reverse_charge(self, company, year):
        """(Ri)genera le scadenze mensili di versamento dell'IVA integrata.

        Una scadenza per mese di registrazione, con versamento entro il 16 del
        mese successivo. Come per lo scadenziario ordinario, si cancellano solo
        le scadenze automatiche ancora aperte: quelle pagate restano.
        """
        company.ensure_one()
        if not company.l10n_it_forfettario_reverse_charge:
            return self.browse()

        bills = company._l10n_it_forfettario_reverse_charge_bills(year)

        self.search([
            ('company_id', '=', company.id),
            ('year', '=', year),
            ('tax_type', '=', 'iva_reverse_charge'),
            ('auto_generated', '=', True),
            ('state', 'in', ('draft', 'confirmed')),
        ]).unlink()

        per_month = {}
        for bill in bills:
            month = bill.invoice_date.month
            amount, moves = per_month.get(month, (0.0, self.env['account.move']))
            per_month[month] = (amount + bill.l10n_it_forfettario_rc_vat_amount, moves | bill)

        deadlines = self.browse()
        for month in sorted(per_month):
            amount, moves = per_month[month]
            if round(amount, 2) <= 0:
                continue
            due = (date(year + 1, 1, IVA_RC_DUE_DAY) if month == 12
                   else date(year, month + 1, IVA_RC_DUE_DAY))
            label = format_date(self.env, date(year, month, 1), date_format='LLLL yyyy')
            deadline = self.create(self._prepare_deadline_vals(
                company, year, 'iva_reverse_charge', due, amount,
                _("IVA Reverse Charge %s") % label,
                _("IVA su %(n)s fatture estere registrate nel mese, da versare con F24 "
                  "e non detraibile in regime forfettario.") % {'n': len(moves)}))
            moves.l10n_it_forfettario_rc_deadline_id = deadline.id
            deadlines |= deadline
        return deadlines

    # ------------------------------------------------------------------
    # Imposta di bollo sulle fatture elettroniche
    # ------------------------------------------------------------------

    @api.model
    def _generate_bollo(self, company, year):
        """(Ri)genera i versamenti trimestrali del bollo sulle fatture elettroniche.

        Conta i bolli dichiarati nelle fatture confermate dell'anno. I trimestri
        sotto 5.000 € si accorpano come consente la norma: il primo col secondo,
        i primi due col terzo. Le scadenze pagate o inserite a mano restano.
        """
        company.ensure_one()
        moves = self.env['account.move'].search([
            ('company_id', '=', company.id),
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('l10n_it_stamp_duty', '>', 0),
        ] + company._l10n_it_forfettario_year_domain(year))
        quarters = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
        for move in moves:
            quarters[(move.invoice_date.month - 1) // 3 + 1] += move.l10n_it_stamp_duty

        # (trimestri coperti, importo): l'accorpamento sposta in avanti i piccoli
        groups = []
        pending = []
        for quarter in (1, 2, 3):
            pending.append(quarter)
            carried = sum(quarters[q] for q in pending)
            if quarter == 3 or carried > BOLLO_DEFER_MAX:
                groups.append((pending, carried))
                pending = []
        groups.append(([4], quarters[4]))

        self.search([
            ('company_id', '=', company.id),
            ('year', '=', year),
            ('tax_type', '=', 'bollo'),
            ('auto_generated', '=', True),
            ('state', 'in', ('draft', 'confirmed')),
        ]).unlink()
        kept = self.search_count([
            ('company_id', '=', company.id), ('year', '=', year), ('tax_type', '=', 'bollo')])

        vals_list = []
        for covered, amount in groups:
            if round(amount, 2) <= 0:
                continue
            last = covered[-1]
            if last == 4:
                # ultimo giorno di febbraio dell'anno dopo
                due = date(year + 1, 3, 1) - timedelta(days=1)
            else:
                due = date(year, *BOLLO_DUE[last])
            label = ("%s°" % covered[0] if len(covered) == 1
                     else "%s°-%s°" % (covered[0], last))
            vals_list.append(self._prepare_deadline_vals(
                company, year, 'bollo', due, amount,
                _("Imposta di bollo fatture elettroniche %(q)s trimestre %(y)s") % {
                    'q': label, 'y': year},
                _("Bolli dichiarati nelle fatture elettroniche del periodo. L'importo "
                  "definitivo è quello calcolato dall'Agenzia delle Entrate nel portale "
                  "Fatture e Corrispettivi.")))
        # Le scadenze rimaste (pagate, manuali) occupano i primi posti in ordine di data
        fresh = vals_list[kept:]
        return self.create(fresh) if fresh else self.browse()

    @api.model
    def _cron_generate_reverse_charge(self):
        """Tiene aggiornate le scadenze IVA man mano che si registrano fatture estere.

        A gennaio si rigenera anche l'anno precedente: le fatture di dicembre si
        versano il 16 gennaio e possono ancora essere state registrate in ritardo.
        """
        today = fields.Date.context_today(self)
        companies = self.env['res.company'].search([
            ('l10n_it_is_forfettario', '=', True),
            ('l10n_it_forfettario_reverse_charge', '=', True),
        ])
        for company in companies:
            self._generate_reverse_charge(company, today.year)
            if today.month == 1:
                self._generate_reverse_charge(company, today.year - 1)
