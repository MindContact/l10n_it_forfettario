# -*- coding: utf-8 -*-

from datetime import date

from markupsafe import Markup

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang, format_date

from .res_company import FORFETTARIO_THRESHOLD, INTRA_EU_GOODS_THRESHOLD


class TaxDashboard(models.TransientModel):
    _name = 'l10n_it_forfettario.dashboard'
    _description = 'Dashboard Salvadanaio Forfettario'

    name = fields.Char(default="Situazione Fiscale Forfettario")

    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    year = fields.Integer(string="Anno Riferimento", default=lambda self: date.today().year)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')

    forecast_basis = fields.Selection([
        ('cashed', 'Solo incassato'),
        ('forecast', 'Incassato + previsioni'),
    ], string="Base di Calcolo Previsionale", default='forecast', required=True,
        help="Determina il fatturato su cui stimare tasse e scadenze: solo quanto "
             "già incassato, oppure includendo fatture da incassare e lavori da fatturare.")

    acconto_method = fields.Selection([
        ('storico', 'Storico (sull\'imposta dell\'anno)'),
        ('previsionale', 'Previsionale (sulla stima dell\'anno prossimo)'),
    ], string="Metodo Acconti", default='storico', required=True,
        help="Il metodo storico calcola gli acconti sull'imposta dell'anno di "
             "competenza. Il previsionale li calcola sul fatturato stimato per "
             "l'anno successivo: utile se il giro d'affari cala, ma versare meno "
             "del dovuto espone a sanzioni.")

    # --- Situazione a consuntivo (principio di cassa) -----------------
    total_revenue = fields.Monetary(string="Fatturato Lordo (Incassato)", compute="_compute_dashboard")
    revenue_prior_years = fields.Monetary(
        string="di cui da Fatture di Anni Precedenti", compute="_compute_dashboard",
        help="Fatture datate in anni precedenti ma incassate in questo: per cassa "
             "fanno reddito nell'anno dell'incasso. L'importo è già compreso nel "
             "Fatturato Lordo (Incassato).")
    taxable_base = fields.Monetary(string="Imponibile Fiscale", compute="_compute_dashboard")
    estimated_inps = fields.Monetary(string="INPS Stimata", compute="_compute_dashboard")
    estimated_imposta = fields.Monetary(string="Imposta Sostitutiva", compute="_compute_dashboard")
    net_income = fields.Monetary(string="Netto in Tasca", compute="_compute_dashboard")
    salvadanaio_amount = fields.Monetary(
        string="Da mettere nel Salvadanaio (Tasse Totali)", compute="_compute_dashboard")

    # --- Entrate previste ---------------------------------------------
    revenue_invoiced_open = fields.Monetary(
        string="Fatturato Emesso da Incassare", compute="_compute_dashboard")
    revenue_unbilled = fields.Monetary(
        string="Lavori da Fatturare (nominale)", compute="_compute_dashboard")
    revenue_unbilled_weighted = fields.Monetary(
        string="Lavori da Fatturare (ponderato)", compute="_compute_dashboard")
    revenue_unbilled_count = fields.Integer(
        string="Numero Lavori Previsti", compute="_compute_dashboard")
    revenue_forecast_total = fields.Monetary(
        string="Entrate Totali Previste Anno", compute="_compute_dashboard")

    # --- Previsione fiscale su base previsionale ----------------------
    taxable_base_forecast = fields.Monetary(
        string="Imponibile Previsto", compute="_compute_dashboard")
    estimated_inps_forecast = fields.Monetary(
        string="INPS Prevista (fine anno)", compute="_compute_dashboard")
    estimated_imposta_forecast = fields.Monetary(
        string="Imposta Prevista (fine anno)", compute="_compute_dashboard")
    salvadanaio_forecast = fields.Monetary(
        string="Salvadanaio Previsto (fine anno)", compute="_compute_dashboard")
    net_income_forecast = fields.Monetary(
        string="Netto Previsto (fine anno)", compute="_compute_dashboard")
    monthly_set_aside = fields.Monetary(
        string="Da Accantonare al Mese", compute="_compute_dashboard",
        help="Quota mensile da mettere da parte nei mesi che restano per coprire "
             "le tasse previste a fine anno.")

    # --- Uscite previste ----------------------------------------------
    deadline_total = fields.Monetary(string="Scadenze Fiscali Totali", compute="_compute_dashboard")
    deadline_paid = fields.Monetary(string="Tasse Già Versate", compute="_compute_dashboard")
    deadline_open = fields.Monetary(string="Tasse Ancora da Versare", compute="_compute_dashboard")
    deadline_overdue = fields.Monetary(string="Tasse Scadute", compute="_compute_dashboard")
    deadline_next_date = fields.Date(string="Prossima Scadenza", compute="_compute_dashboard")
    deadline_next_amount = fields.Monetary(
        string="Importo Prossima Scadenza", compute="_compute_dashboard")
    deadline_count = fields.Integer(string="Numero Scadenze", compute="_compute_dashboard")
    bills_open = fields.Monetary(
        string="Fatture Fornitore da Pagare", compute="_compute_dashboard")
    outflow_forecast_total = fields.Monetary(
        string="Uscite Totali Previste Anno", compute="_compute_dashboard")

    # --- IVA reverse charge sugli acquisti esteri -----------------------
    rc_enabled = fields.Boolean(
        related='company_id.l10n_it_forfettario_reverse_charge',
        string="Reverse Charge Attivo")
    rc_vat_year = fields.Monetary(
        string="IVA Reverse Charge dell'Anno", compute="_compute_dashboard",
        help="IVA da versare sulle fatture estere registrate nell'anno. "
             "In regime forfettario non è detraibile: è un'uscita netta.")
    rc_bill_count = fields.Integer(
        string="Fatture Estere Integrate", compute="_compute_dashboard")
    rc_deadline_open = fields.Monetary(
        string="IVA Reverse Charge da Versare", compute="_compute_dashboard")
    rc_goods_intra_eu = fields.Monetary(
        string="Acquisti Intra-UE di Beni", compute="_compute_dashboard")
    rc_goods_alert = fields.Boolean(
        string="Soglia Beni Intra-UE Superata", compute="_compute_dashboard")

    # --- Deduzione contributi ------------------------------------------
    inps_paid_year = fields.Monetary(
        string="Contributi Versati nell'Anno", compute="_compute_dashboard",
        help="Somma delle scadenze INPS marcate come pagate con data di versamento "
             "nell'anno selezionato.")
    imposta_versato = fields.Monetary(
        string="Imposta con Criterio Versato", compute="_compute_dashboard",
        help="Imposta sostitutiva deducendo i soli contributi effettivamente versati.")
    imposta_deduction_delta = fields.Monetary(
        string="Differenza tra i Due Criteri", compute="_compute_dashboard")
    # Calcolato e non related: su un record non salvato il related restava vuoto
    deduction_basis = fields.Selection(
        selection=lambda self: self.env['res.company']._fields[
            'l10n_it_forfettario_deduction_basis'].selection,
        string="Criterio di Deduzione", compute="_compute_dashboard")
    taxes_paid_for_year = fields.Monetary(
        string="Già Versato per l'Anno", compute="_compute_dashboard",
        help="Rate fisse INPS dell'anno e acconti di imposta e contributi già "
             "pagati per quest'anno d'imposta.")

    # --- Liquidità e copertura ----------------------------------------
    liquidity_available = fields.Monetary(
        string="Liquidità Disponibile (Banca/Cassa)", compute="_compute_dashboard")
    salvadanaio_balance = fields.Monetary(
        string="Saldo Conto Salvadanaio", compute="_compute_dashboard")
    salvadanaio_journal_id = fields.Many2one(
        'account.journal', string="Conto Salvadanaio", compute="_compute_dashboard",
        help="Registro di banca riservato alle tasse, scelto in Impostazioni. "
             "Copertura e accantonamenti si misurano sul suo saldo.")
    salvadanaio_journal_set = fields.Boolean(
        string="Conto Salvadanaio Configurato", compute="_compute_dashboard")
    salvadanaio_gap = fields.Monetary(
        string="Copertura Mancante", compute="_compute_dashboard",
        help="Differenza tra le tasse ancora da versare e la liquidità che le copre: "
             "il conto salvadanaio se configurato, altrimenti la liquidità complessiva.")
    cash_flow_forecast = fields.Monetary(
        string="Saldo Previsto Fine Anno", compute="_compute_dashboard")

    # --- Soglie --------------------------------------------------------
    threshold_progress = fields.Float(string="Progresso Soglia 85k (%)", compute="_compute_dashboard")
    threshold_alert = fields.Boolean(string="Allarme Soglia Superata", compute="_compute_dashboard")
    threshold_progress_forecast = fields.Float(
        string="Progresso Soglia 85k Previsto (%)", compute="_compute_dashboard")
    threshold_alert_forecast = fields.Boolean(
        string="Allarme Soglia Prevista", compute="_compute_dashboard")

    # --- Aliquota agevolata 5% ------------------------------------------
    startup_last_year = fields.Integer(
        string="Ultimo Anno con Aliquota 5%", compute="_compute_dashboard")
    startup_is_last_year = fields.Boolean(
        string="Ultimo Anno Agevolato", compute="_compute_dashboard")
    startup_rate_expired = fields.Boolean(
        string="Aliquota 5% Scaduta", compute="_compute_dashboard")

    # --- Requisiti di permanenza nel regime -----------------------------
    requirement_id = fields.Many2one(
        'l10n_it_forfettario.requirements', string="Scheda Requisiti",
        compute="_compute_dashboard")
    requirement_missing = fields.Boolean(
        string="Requisiti da Compilare", compute="_compute_dashboard")
    requirement_employee_income = fields.Monetary(
        string="Redditi da Lavoro Dipendente", compute="_compute_dashboard")
    requirement_staff_costs = fields.Monetary(
        string="Spese per Personale", compute="_compute_dashboard")
    requirement_employee_alert = fields.Boolean(
        string="Limite Redditi Superato", compute="_compute_dashboard")
    requirement_staff_alert = fields.Boolean(
        string="Limite Spese Superato", compute="_compute_dashboard")

    # --- Controlli di configurazione e calendario dei versamenti --------
    config_issues = fields.Text(
        string="Configurazione da Completare", compute="_compute_dashboard")
    payment_calendar = fields.Html(
        string="Calendario dei Versamenti", compute="_compute_dashboard", sanitize=False)
    calendar_monthly_need = fields.Monetary(
        string="Da Accantonare al Mese per Coprire le Scadenze",
        compute="_compute_dashboard",
        help="Quanto versare ogni mese sul conto delle tasse, da questo mese, perché "
             "il saldo basti a ogni scadenza già in calendario. Diverso da "
             "«Da Accantonare al Mese», che guarda alle tasse maturate sugli incassi.")

    def _payment_calendar(self, company, year, coverage):
        """Versamenti mese per mese nell'anno solare, a confronto col saldo.

        Ritorna la tabella HTML e la quota mensile minima che tiene il saldo
        sopra lo zero a ogni scadenza.
        """
        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        today = fields.Date.context_today(self)
        currency = company.currency_id
        year_start, year_end = date(year, 1, 1), date(year, 12, 31)
        open_deadlines = Deadline.search([
            ('company_id', '=', company.id),
            ('state', 'in', ('draft', 'confirmed')),
            ('date_due', '<=', year_end),
        ])
        paid_deadlines = Deadline.search([
            ('company_id', '=', company.id),
            ('amount_paid', '>', 0),
            ('payment_date', '>=', year_start),
            ('payment_date', '<=', year_end),
        ])

        def money(amount):
            return formatLang(self.env, amount, currency_obj=currency) if amount else ''

        def months_from_today(day):
            return max(1, (day.year - today.year) * 12 + day.month - today.month + 1)

        rows = []
        balance = coverage
        need = 0.0
        earlier = open_deadlines.filtered(lambda d: d.date_due < year_start)
        if earlier:
            due = sum(earlier.mapped('amount_residual'))
            balance -= due
            need = max(need, -balance)
            rows.append((_("Arretrati e anni precedenti"), due, 0.0, balance, True))
        for month in range(1, 13):
            first = date(year, month, 1)
            due = sum(open_deadlines.filtered(
                lambda d: d.date_due.year == year and d.date_due.month == month
            ).mapped('amount_residual'))
            paid = sum(paid_deadlines.filtered(
                lambda d: d.payment_date.month == month).mapped('amount_paid'))
            balance -= due
            if due:
                need = max(need, -balance / months_from_today(first))
            past = (year, month) < (today.year, today.month)
            label = format_date(self.env, first, date_format='LLLL').capitalize()
            rows.append((label, due, paid, balance, bool(due) or not past))

        html = Markup(
            '<table class="table table-sm table-hover mb-0"><thead><tr>'
            '<th>%s</th><th class="text-end">%s</th><th class="text-end">%s</th>'
            '<th class="text-end">%s</th></tr></thead><tbody>'
        ) % (_("Mese"), _("Da versare"), _("Già versato"),
             _("Saldo del conto dopo i versamenti"))
        for label, due, paid, after, show_balance in rows:
            html += Markup(
                '<tr><td>%s</td><td class="text-end">%s</td><td class="text-end text-muted">%s</td>'
                '<td class="text-end %s">%s</td></tr>'
            ) % (label, money(due), money(paid),
                 'text-danger fw-bold' if show_balance and after < 0 else '',
                 formatLang(self.env, after, currency_obj=currency) if show_balance else '')
        html += Markup('</tbody></table>')
        return html, round(max(0.0, need), 2)

    @api.depends('company_id', 'year', 'forecast_basis', 'acconto_method')
    def _compute_dashboard(self):
        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        Requirements = self.env['l10n_it_forfettario.requirements']
        today = fields.Date.context_today(self)

        for record in self:
            company = record.company_id
            year = record.year

            # 1. Incassato (principio di cassa) e tasse a consuntivo
            forecast_revenue = company._l10n_it_forfettario_forecast_revenue(year)
            deduction = company._l10n_it_forfettario_deduction_amount(year)
            taxes = company._l10n_it_forfettario_compute_taxes(
                forecast_revenue['cashed'], inps_deductible=deduction, year=year)

            record.total_revenue = taxes['revenue']
            record.revenue_prior_years = company._l10n_it_forfettario_cashed_prior_years(year)
            record.taxable_base = taxes['taxable']
            record.estimated_inps = taxes['inps']
            record.estimated_imposta = taxes['imposta']
            record.salvadanaio_amount = taxes['total_taxes']
            record.net_income = taxes['net']

            # 2. Entrate previste: fatture emesse non incassate + lavori non fatturati
            record.revenue_invoiced_open = forecast_revenue['invoiced_open']
            record.revenue_unbilled = forecast_revenue['unbilled']
            record.revenue_unbilled_weighted = forecast_revenue['unbilled_weighted']
            record.revenue_unbilled_count = forecast_revenue['unbilled_count']
            record.revenue_forecast_total = forecast_revenue['total']

            # 3. Previsione fiscale a fine anno
            basis = (record.revenue_forecast_total
                     if record.forecast_basis == 'forecast' else record.total_revenue)
            forecast = company._l10n_it_forfettario_compute_taxes(
                basis, inps_deductible=deduction, year=year)
            record.taxable_base_forecast = forecast['taxable']
            record.estimated_inps_forecast = forecast['inps']
            record.estimated_imposta_forecast = forecast['imposta']
            record.salvadanaio_forecast = forecast['total_taxes']
            record.net_income_forecast = forecast['net']

            months_left = 12 - today.month + 1 if year == today.year else (12 if year > today.year else 1)
            # Quel che è già stato versato per l'anno non va accantonato una seconda volta
            paid = Deadline.search([
                ('company_id', '=', company.id), ('state', '=', 'paid'),
                '|', '&', ('year', '=', year), ('tax_type', '=', 'inps_fisso'),
                '&', ('year', '=', year - 1), ('tax_type', 'in', (
                    'imposta_acconto_1', 'imposta_acconto_2',
                    'inps_acconto_1', 'inps_acconto_2')),
            ])
            record.taxes_paid_for_year = round(sum(paid.mapped('amount_paid')), 2)
            record.deduction_basis = company.l10n_it_forfettario_deduction_basis
            record.monthly_set_aside = round(
                max(0.0, forecast['total_taxes'] - record.taxes_paid_for_year)
                / max(1, months_left), 2)

            # 4. Uscite previste: scadenziario fiscale + fatture fornitore aperte
            deadlines = Deadline.search([
                ('company_id', '=', company.id),
                ('state', '!=', 'cancelled'),
                ('date_due', '>=', date(year, 1, 1)),
                ('date_due', '<=', date(year, 12, 31)),
            ])
            open_deadlines = deadlines.filtered(lambda d: d.state != 'paid')
            record.deadline_count = len(deadlines)
            record.deadline_total = round(sum(deadlines.mapped('amount')), 2)
            record.deadline_paid = round(sum(deadlines.mapped('amount_paid')), 2)
            record.deadline_open = round(sum(open_deadlines.mapped('amount_residual')), 2)
            record.deadline_overdue = round(sum(
                deadlines.filtered('is_overdue').mapped('amount_residual')), 2)

            next_deadline = open_deadlines.filtered(
                lambda d: d.date_due >= today).sorted('date_due')[:1]
            record.deadline_next_date = next_deadline.date_due if next_deadline else False
            record.deadline_next_amount = next_deadline.amount_residual if next_deadline else 0.0

            record.bills_open = company._l10n_it_forfettario_open_bills(year)
            record.outflow_forecast_total = round(record.deadline_open + record.bills_open, 2)

            # 4b. IVA reverse charge: dettaglio di una parte delle scadenze sopra
            rc_deadlines = open_deadlines.filtered(
                lambda d: d.tax_type == 'iva_reverse_charge')
            record.rc_deadline_open = round(sum(rc_deadlines.mapped('amount_residual')), 2)
            if company.l10n_it_forfettario_reverse_charge:
                rc_bills = company._l10n_it_forfettario_reverse_charge_bills(year)
                record.rc_vat_year = round(
                    sum(rc_bills.mapped('l10n_it_forfettario_rc_vat_amount')), 2)
                record.rc_bill_count = len(rc_bills)
                record.rc_goods_intra_eu = company._l10n_it_forfettario_intra_eu_goods(year)
            else:
                record.rc_vat_year = 0.0
                record.rc_bill_count = 0
                record.rc_goods_intra_eu = 0.0
            record.rc_goods_alert = record.rc_goods_intra_eu >= INTRA_EU_GOODS_THRESHOLD

            # 4c. Contributi: maturato a confronto con il versato, sempre entrambi
            inps_paid = company._l10n_it_forfettario_inps_paid(year)
            record.inps_paid_year = inps_paid
            cashed = forecast_revenue['cashed']
            imposta_maturato = company._l10n_it_forfettario_compute_taxes(
                cashed, year=year)['imposta']
            record.imposta_versato = company._l10n_it_forfettario_compute_taxes(
                cashed, inps_deductible=inps_paid, year=year)['imposta']
            record.imposta_deduction_delta = round(
                record.imposta_versato - imposta_maturato, 2)

            # 5. Liquidità e copertura
            record.liquidity_available = company._l10n_it_forfettario_liquidity()
            record.salvadanaio_balance = company._l10n_it_forfettario_salvadanaio_balance()
            record.salvadanaio_journal_id = company.l10n_it_forfettario_salvadanaio_journal_id
            record.salvadanaio_journal_set = bool(record.salvadanaio_journal_id)
            # Se il salvadanaio è un conto dedicato, la copertura si misura su quello
            coverage = (record.salvadanaio_balance if record.salvadanaio_journal_set
                        else record.liquidity_available)
            record.salvadanaio_gap = round(max(0.0, record.deadline_open - coverage), 2)
            record.payment_calendar, record.calendar_monthly_need = (
                self._payment_calendar(company, year, coverage))
            record.config_issues = "\n".join(
                company._l10n_it_forfettario_config_issues(year)) or False
            record.cash_flow_forecast = round(
                record.liquidity_available + record.revenue_invoiced_open
                + record.revenue_unbilled_weighted - record.outflow_forecast_total, 2)

            # 6. Soglie
            record.threshold_progress = min(
                100.0, (record.total_revenue / FORFETTARIO_THRESHOLD) * 100.0) if record.total_revenue > 0 else 0.0
            record.threshold_alert = record.total_revenue >= FORFETTARIO_THRESHOLD
            record.threshold_progress_forecast = min(
                100.0, (record.revenue_forecast_total / FORFETTARIO_THRESHOLD) * 100.0) if record.revenue_forecast_total > 0 else 0.0
            record.threshold_alert_forecast = (
                record.revenue_forecast_total >= FORFETTARIO_THRESHOLD
                and not record.threshold_alert)

            # 7. Aliquota agevolata al 5%
            startup = company._l10n_it_forfettario_startup_info(year)
            record.startup_last_year = startup['last_year']
            record.startup_is_last_year = startup['is_last_year']
            record.startup_rate_expired = startup['expired']

            # 8. Requisiti di permanenza nel regime
            requirement = Requirements._get_for_year(company, year)
            record.requirement_id = requirement
            record.requirement_missing = not requirement
            record.requirement_employee_income = requirement.employee_income if requirement else 0.0
            record.requirement_staff_costs = requirement.staff_costs if requirement else 0.0
            record.requirement_employee_alert = bool(requirement and requirement.employee_income_alert)
            record.requirement_staff_alert = bool(requirement and requirement.staff_costs_alert)

    # ------------------------------------------------------------------
    # Azioni
    # ------------------------------------------------------------------

    def action_setup_salvadanaio(self):
        """Apre la scelta del conto salvadanaio, senza passare dalle Impostazioni."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Conto Salvadanaio"),
            'res_model': 'l10n_it_forfettario.salvadanaio.setup',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_company_id': self.company_id.id},
        }

    def action_open_guide(self):
        self.ensure_one()
        return self.env['ir.actions.act_window']._for_xml_id(
            'l10n_it_forfettario.action_l10n_it_forfettario_guide')

    def action_refresh(self):
        self.ensure_one()
        self.invalidate_recordset()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Salvadanaio Forfettario"),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_generate_deadlines(self):
        """Rigenera lo scadenziario fiscale stimato per l'anno selezionato."""
        self.ensure_one()
        basis = (self.revenue_forecast_total
                 if self.forecast_basis == 'forecast' else self.total_revenue)
        acconto_revenue = None
        if self.acconto_method == 'previsionale':
            # La stima dell'anno prossimo arriva dagli incassi già previsti per quell'anno
            acconto_revenue = self.company_id._l10n_it_forfettario_forecast_revenue(
                self.year + 1)['total']
        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        Deadline._generate_for_year(
            self.company_id, self.year, revenue=basis, acconto_revenue=acconto_revenue)
        # Le scadenze IVA hanno un generatore proprio, ma vanno riallineate insieme
        Deadline._generate_reverse_charge(self.company_id, self.year)
        Deadline._generate_bollo(self.company_id, self.year)
        return self.action_open_deadlines()

    def action_open_deadlines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Scadenziario Fiscale %s") % self.year,
            'res_model': 'l10n_it_forfettario.tax.deadline',
            'view_mode': 'list,form,calendar',
            'domain': [('company_id', '=', self.company_id.id)],
            'context': {
                'default_company_id': self.company_id.id,
                'default_year': self.year,
                'search_default_group_by_year': 1,
            },
            'target': 'current',
        }

    def action_set_aside(self):
        """Apre il wizard di accantonamento con la quota mensile già proposta."""
        self.ensure_one()
        company = self.company_id
        journal = company.l10n_it_forfettario_salvadanaio_journal_id
        if not journal:
            raise UserError(_(
                "Configura prima il registro del salvadanaio fiscale nelle "
                "impostazioni Forfettario: serve un conto separato da quello "
                "che usi per vivere."))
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
                'default_amount': self.monthly_set_aside,
                'default_journal_dest_id': journal.id,
                'default_journal_source_id': source.id if source else False,
                'default_reference': _("Accantonamento imposte %s") % self.year,
            },
        }

    def action_open_cash_flow(self):
        """Apre grafico e pivot dell'andamento entrate/uscite dell'anno."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Andamento %s") % self.year,
            'res_model': 'l10n_it_forfettario.cash.flow',
            'view_mode': 'graph,pivot,list',
            'domain': [
                ('company_id', '=', self.company_id.id),
                ('year', '=', self.year),
            ],
            'target': 'current',
        }

    def action_open_threshold_chart(self):
        """Cumulato del fatturato emesso verso la soglia degli 85.000 €."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Cumulato verso gli 85.000 € — %s") % self.year,
            'res_model': 'l10n_it_forfettario.cash.flow',
            'view_mode': 'graph,list',
            'views': [
                (self.env.ref(
                    'l10n_it_forfettario.view_l10n_it_forfettario_cash_flow_graph_cumulative').id,
                 'graph'),
                (False, 'list'),
            ],
            'domain': [
                ('company_id', '=', self.company_id.id),
                ('year', '=', self.year),
                ('flow_type', '=', 'invoice'),
            ],
            'target': 'current',
        }

    def action_open_annual_report(self):
        """Apre il wizard di stampa del quadro fiscale annuale."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Quadro Fiscale Annuale"),
            'res_model': 'l10n_it_forfettario.annual.report',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_company_id': self.company_id.id,
                'default_year': self.year,
            },
        }

    def action_open_reverse_charge_bills(self):
        """Elenca le fatture estere integrate nell'anno."""
        self.ensure_one()
        bills = self.company_id._l10n_it_forfettario_reverse_charge_bills(self.year)
        return {
            'type': 'ir.actions.act_window',
            'name': _("Fatture Estere in Reverse Charge %s") % self.year,
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', bills.ids)],
            'target': 'current',
        }

    def action_open_simulator(self):
        """Apre il simulatore 'cosa succede se incasso altri X'."""
        self.ensure_one()
        simulator = self.env['l10n_it_forfettario.simulator'].create({
            'company_id': self.company_id.id,
            'year': self.year,
            'base_type': self.forecast_basis,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _("Simulatore Fiscale"),
            'res_model': 'l10n_it_forfettario.simulator',
            'res_id': simulator.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_open_requirements(self):
        """Apre (o crea) la scheda dei requisiti di permanenza dell'anno."""
        self.ensure_one()
        Requirements = self.env['l10n_it_forfettario.requirements']
        requirement = Requirements._get_for_year(self.company_id, self.year)
        if not requirement:
            requirement = Requirements.create({
                'company_id': self.company_id.id,
                'year': self.year,
            })
        return {
            'type': 'ir.actions.act_window',
            'name': _("Requisiti Regime %s") % self.year,
            'res_model': 'l10n_it_forfettario.requirements',
            'res_id': requirement.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_open_expected_revenues(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Lavori da Fatturare"),
            'res_model': 'l10n_it_forfettario.expected.revenue',
            'view_mode': 'list,form',
            'domain': [('company_id', '=', self.company_id.id)],
            'context': {
                'default_company_id': self.company_id.id,
                'search_default_open': 1,
            },
            'target': 'current',
        }
