# -*- coding: utf-8 -*-

from datetime import date

from odoo import models, fields, api, _

# Costanti normative del regime forfettario (aggiornare qui a ogni variazione di legge)
FORFETTARIO_THRESHOLD = 85000.0          # soglia di permanenza nel regime
FORFETTARIO_THRESHOLD_EXIT = 100000.0    # oltre questa soglia si esce immediatamente
RIVALSA_INPS_RATE = 4.0                  # rivalsa INPS gestione separata (%)
STARTUP_RATE_YEARS = 5                   # durata dell'aliquota agevolata al 5%
LIMITE_REDDITI_DIPENDENTE = 30000.0      # redditi da lavoro dipendente/pensione
LIMITE_SPESE_PERSONALE = 20000.0         # spese lorde per personale e collaboratori
IVA_ORDINARIA = 22.0                     # aliquota IVA ordinaria per l'integrazione
INTRA_EU_GOODS_THRESHOLD = 10000.0       # soglia annua acquisti intra-UE di beni


class ResCompany(models.Model):
    _inherit = 'res.company'

    l10n_it_is_forfettario = fields.Boolean(
        string='Regime Forfettario',
        help="Attiva le funzioni e le automazioni per il Regime Forfettario."
    )

    l10n_it_forfettario_ateco_coef = fields.Float(
        string='Coefficiente di Redditività ATECO (%)',
        default=67.0,
        help="Es. 67.0 per Sviluppo Software (62.01.00)"
    )

    l10n_it_forfettario_imposta_rate = fields.Selection([
        ('5', '5% (Start-up / Primi 5 anni)'),
        ('15', '15% (Ordinario Forfettario)')
    ], string="Aliquota Imposta Sostitutiva", default='15')

    l10n_it_forfettario_inps_type = fields.Selection([
        ('gestione_separata', 'Gestione Separata'),
        ('commercianti', 'Artigiani e Commercianti')
    ], string="Tipo Cassa INPS", default='gestione_separata')

    l10n_it_forfettario_inps_rate = fields.Float(
        string='Aliquota INPS (%)',
        default=26.07,
        help="Aliquota per la gestione separata o sull'eccedenza del minimale."
    )

    l10n_it_forfettario_inps_fixed = fields.Float(
        string='Quota Fissa INPS (€)',
        default=0.0,
        help="Quota fissa annuale (es. ~4200€ per Artigiani e Commercianti)."
    )

    l10n_it_forfettario_inps_minimale = fields.Float(
        string='Minimale INPS Artigiani/Commercianti (€)',
        default=18415.0,
        help="Reddito minimale sul quale è dovuta la sola quota fissa. "
             "Oltre tale soglia si applica l'aliquota sull'eccedenza."
    )

    l10n_it_forfettario_inps_reduction = fields.Boolean(
        string='Riduzione INPS 35%',
        help="Applica la riduzione del 35% dei contributi (solo per Artigiani e Commercianti che ne fanno richiesta)."
    )

    l10n_it_forfettario_inps_reduction_date = fields.Date(
        string='Domanda di Riduzione Presentata il',
        help="La riduzione del 35% non è automatica: si chiede all'INPS (entro il "
             "28 febbraio dell'anno da cui decorre, o subito per chi apre l'attività) "
             "e vale finché non vi si rinuncia o si esce dal regime. Annota qui la "
             "data della domanda, così sai a quale titolo la stai applicando."
    )

    l10n_it_forfettario_rivalsa_inps = fields.Boolean(
        string='Rivalsa INPS 4% in Fattura',
        help="Aggiunge automaticamente una riga per la rivalsa INPS al 4% in fattura."
    )

    l10n_it_forfettario_bollo_charge = fields.Boolean(
        string='Addebita il Bollo al Cliente',
        default=True,
        help="Se attivo, oltre 77,47 € la fattura riceve una riga da 2 € a carico del "
             "cliente. Se spento il bollo resta a carico tuo: viene solo dichiarato "
             "nella fattura elettronica (Dati Bollo), senza righe e senza toccare il totale. "
             "Senza effetto se è installato il modulo OCA del bollo (l10n_it_account_stamp), "
             "che in quel caso gestisce il bollo da solo."
    )

    l10n_it_forfettario_diritto_camerale = fields.Float(
        string='Diritto Camerale Annuo (€)',
        default=0.0,
        help="Importo annuo del diritto camerale (dovuto dalle imprese iscritte al Registro Imprese). "
             "Se valorizzato viene inserito automaticamente nello scadenziario fiscale."
    )

    l10n_it_forfettario_data_inizio_attivita = fields.Date(
        string='Data Inizio Attività',
        help="Serve a calcolare la scadenza dell'aliquota agevolata al 5%, valida per i "
             "primi 5 anni di attività."
    )

    l10n_it_forfettario_reminder_days_first = fields.Integer(
        string='Primo Promemoria Scadenze (giorni)',
        default=15,
        help="Giorni di anticipo del primo promemoria sulle scadenze fiscali. 0 disattiva."
    )

    l10n_it_forfettario_reminder_days_second = fields.Integer(
        string='Secondo Promemoria Scadenze (giorni)',
        default=5,
        help="Giorni di anticipo del secondo promemoria sulle scadenze fiscali. 0 disattiva."
    )

    l10n_it_forfettario_reverse_charge = fields.Boolean(
        string='Gestisci Reverse Charge Acquisti Esteri',
        help="Calcola l'IVA da integrare sulle fatture di fornitori esteri e genera "
             "le relative scadenze di versamento (F24, entro il 16 del mese successivo)."
    )

    l10n_it_forfettario_rc_vat_rate = fields.Float(
        string='Aliquota IVA Reverse Charge (%)',
        default=IVA_ORDINARIA,
        help="Aliquota applicata di default nell'integrazione delle fatture estere. "
             "Modificabile sulla singola fattura per operazioni ad aliquota ridotta."
    )

    l10n_it_forfettario_cash_basis = fields.Selection([
        ('payment', 'Data di incasso effettiva (riconciliazioni)'),
        ('invoice_date', 'Data documento delle fatture incassate'),
    ], string='Criterio di Cassa', default='payment',
        help="Come si determina il fatturato dell'anno. Il criterio corretto per il "
             "regime forfettario è la data di incasso: una fattura di dicembre "
             "incassata a gennaio è reddito dell'anno successivo. Il criterio per "
             "data documento è più rapido ma approssimativo."
    )

    l10n_it_forfettario_deduction_basis = fields.Selection([
        ('maturato', 'Contributi maturati (prudenziale)'),
        ('versato', 'Contributi effettivamente versati (norma)'),
    ], string='Deduzione Contributi', default='maturato',
        help="La norma consente di dedurre i contributi effettivamente versati "
             "nell'anno. Il criterio per maturazione sovrastima la deduzione e "
             "quindi sottostima l'imposta: è prudenziale per l'accantonamento, "
             "meno aderente alla dichiarazione."
    )

    l10n_it_forfettario_acconto_split = fields.Selection([
        ('50_50', 'Due rate uguali (50% e 50%)'),
        ('40_60', '40% a giugno e 60% a novembre'),
    ], string="Ripartizione Acconti d'Imposta", default='50_50', required=True,
        help="Come si divide l'acconto dell'imposta sostitutiva fra giugno e "
             "novembre. Forfettari e soggetti ISA versano due rate uguali "
             "(art. 58 DL 124/2019); la ripartizione 40% / 60% è quella degli "
             "altri contribuenti. Il totale non cambia: usa quella che applica "
             "il commercialista, così lo scadenziario coincide con i suoi F24."
    )

    l10n_it_forfettario_salvadanaio_journal_id = fields.Many2one(
        'account.journal', string='Registro Salvadanaio Fiscale', check_company=True,
        domain="[('type', 'in', ('bank', 'cash'))]",
        help="Conto dedicato all'accantonamento delle imposte. Se valorizzato, la "
             "copertura delle tasse si misura su questo saldo e non sulla liquidità "
             "complessiva, che comprende anche il denaro destinato a vivere."
    )

    l10n_it_forfettario_tax_account_id = fields.Many2one(
        'account.account', string='Conto Imposte e Contributi',
        help="Contropartita dei versamenti F24 registrati dallo scadenziario "
             "(per una ditta individuale, di norma il conto dei prelievi del "
             "titolare o un conto di costo per imposte). Proposto a ogni versamento."
    )

    l10n_it_forfettario_set_aside_reminder = fields.Boolean(
        string='Promemoria di Accantonamento', default=True,
        help="All'incasso di una fattura crea un'attività con la quota da "
             "spostare sul conto salvadanaio."
    )

    # ------------------------------------------------------------------
    # Helper di calcolo (usati da dashboard e scadenziario)
    # ------------------------------------------------------------------

    def _l10n_it_forfettario_config_issues(self, year=None):
        """Dati mancanti o incoerenti che falsano i calcoli.

        Le formule hanno valori di ripiego per non fermarsi: qui si dice
        all'utente quando li stanno usando.
        """
        self.ensure_one()
        issues = []
        if not self.l10n_it_forfettario_ateco_coef:
            issues.append(_(
                "Coefficiente di redditività ATECO non impostato: i calcoli usano il 67%."))
        params = self._l10n_it_forfettario_inps_params(year)
        commercianti = self.l10n_it_forfettario_inps_type == 'commercianti'
        if not params['rate']:
            issues.append(_(
                "Aliquota INPS non impostata: i calcoli usano il %s%%.")
                % ('24' if commercianti else '26,07'))
        if commercianti and not params['fixed']:
            issues.append(_(
                "Quota fissa INPS non impostata: i contributi fissi risultano a zero."))
        if commercianti and not params['minimale']:
            issues.append(_(
                "Minimale INPS non impostato: i calcoli usano 18.415 €."))
        if 'l10n_it_tax_system' in self._fields and self.l10n_it_tax_system != 'RF19':
            issues.append(_(
                "Il regime fiscale dell'azienda non è RF19 (Regime forfettario): le "
                "fatture elettroniche riporterebbero un regime diverso."))
        current_year = fields.Date.context_today(self).year
        rates = self.env['l10n_it_forfettario.legal.interest']._rates()
        if current_year not in rates:
            issues.append(_(
                "Tasso di interesse legale %(year)s non registrato: il ravvedimento "
                "usa quello del %(last)s.") % {'year': current_year, 'last': max(rates)})
        return issues

    def _l10n_it_forfettario_inps_params(self, year=None):
        """Aliquota, quota fissa e minimale INPS validi per l'anno.

        La riga dell'anno, se c'è, prevale sulle impostazioni.
        """
        self.ensure_one()
        params = {
            'rate': self.l10n_it_forfettario_inps_rate,
            'fixed': self.l10n_it_forfettario_inps_fixed,
            'minimale': self.l10n_it_forfettario_inps_minimale,
        }
        if year:
            row = self.env['l10n_it_forfettario.inps.year'].search([
                ('company_id', '=', self.id), ('year', '=', year)], limit=1)
            if row:
                params = {
                    'rate': row.inps_rate,
                    'fixed': row.inps_fixed,
                    'minimale': row.inps_minimale,
                }
        return params

    def _l10n_it_forfettario_compute_taxes(self, revenue, inps_deductible=None, year=None):
        """Calcola imponibile, INPS e imposta sostitutiva su un dato fatturato.

        Ritorna un dizionario con il dettaglio, in modo che sia la dashboard sia
        il generatore dello scadenziario usino la stessa identica formula.

        ``inps_deductible`` sostituisce i contributi *maturati* nella deduzione
        dall'imponibile: serve al criterio per cassa, dove si deduce solo quanto
        effettivamente versato nell'anno. ``None`` mantiene il maturato.

        ``year`` sceglie i parametri INPS di quell'anno, se registrati.
        """
        self.ensure_one()
        revenue = revenue or 0.0

        ateco_coef = (self.l10n_it_forfettario_ateco_coef or 67.0) / 100.0
        taxable = revenue * ateco_coef

        inps_fixed = 0.0
        inps_variable = 0.0
        params = self._l10n_it_forfettario_inps_params(year)

        if self.l10n_it_forfettario_inps_type == 'commercianti':
            inps_fixed = params['fixed'] or 0.0
            inps_rate = (params['rate'] or 24.0) / 100.0
            minimale = params['minimale'] or 18415.0
            if taxable > minimale:
                inps_variable = (taxable - minimale) * inps_rate
            if self.l10n_it_forfettario_inps_reduction:
                # Riduzione contributiva del 35% su quota fissa ed eccedenza
                inps_fixed *= 0.65
                inps_variable *= 0.65
        else:  # Gestione Separata: solo quota percentuale, nessun minimale
            inps_rate = (params['rate'] or 26.07) / 100.0
            inps_variable = taxable * inps_rate

        inps = inps_fixed + inps_variable

        # I contributi previdenziali sono deducibili dall'imponibile
        deductible = inps if inps_deductible is None else max(0.0, inps_deductible)
        taxable_for_imposta = max(0.0, taxable - deductible)
        imposta_rate = float(self.l10n_it_forfettario_imposta_rate or '15') / 100.0
        imposta = taxable_for_imposta * imposta_rate

        return {
            'revenue': round(revenue, 2),
            'taxable': round(taxable, 2),
            'inps_fixed': round(inps_fixed, 2),
            'inps_variable': round(inps_variable, 2),
            'inps': round(inps, 2),
            'inps_deductible': round(deductible, 2),
            'taxable_for_imposta': round(taxable_for_imposta, 2),
            'imposta': round(imposta, 2),
            'total_taxes': round(inps + imposta, 2),
            'net': round(revenue - inps - imposta, 2),
        }

    def _l10n_it_forfettario_effective_rate(self, year):
        """Quota di ogni euro incassato che se ne va in imposta e contributi.

        Misurata sulle entrate previste dell'anno (incassato, fatture aperte,
        lavori previsti): comprende la quota fissa INPS, quindi accantonare
        questa percentuale di ogni incasso copre tutto il dovuto.
        """
        self.ensure_one()
        revenue = self._l10n_it_forfettario_forecast_revenue(year)['total']
        if revenue <= 0:
            return 0.0
        taxes = self._l10n_it_forfettario_compute_taxes(revenue, year=year)
        return min(1.0, taxes['total_taxes'] / revenue)

    def _l10n_it_forfettario_year_domain(self, year, field='invoice_date'):
        return [
            (field, '>=', date(year, 1, 1)),
            (field, '<=', date(year, 12, 31)),
        ]

    def _l10n_it_forfettario_cashed_revenue(self, year):
        """Fatturato incassato nell'anno (principio di cassa).

        Due criteri, secondo la configurazione: incassi effettivi ricavati dalle
        riconciliazioni (corretto) oppure data documento delle fatture risultate
        pagate (rapido ma approssimativo). La marca da bollo è sempre esclusa,
        perché non è compenso imponibile.
        """
        self.ensure_one()
        if self.l10n_it_forfettario_cash_basis == 'invoice_date':
            return self._l10n_it_forfettario_cashed_revenue_by_date(year)
        return self._l10n_it_forfettario_cashed_revenue_by_payment(year)

    def _l10n_it_forfettario_cashed_revenue_by_date(self, year):
        """Criterio approssimato: fatture con data documento nell'anno e già incassate."""
        self.ensure_one()
        moves = self.env['account.move'].search([
            ('company_id', '=', self.id),
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ('paid', 'in_payment', 'reversed')),
        ] + self._l10n_it_forfettario_year_domain(year))
        return round(sum(moves.mapped('l10n_it_forfettario_taxable_revenue')), 2)

    def _l10n_it_forfettario_cashed_amounts(self, year):
        """Quanto è stato effettivamente incassato nell'anno, fattura per fattura.

        Si parte dalle riconciliazioni con data nell'anno — non dalle fatture —
        così una fattura di dicembre incassata a gennaio finisce nell'anno giusto,
        e gli incassi parziali pesano per la quota realmente riscossa.

        Ritorna ``{account.move: importo incassato in valuta aziendale}``.
        """
        self.ensure_one()
        partials = self.env['account.partial.reconcile'].search([
            ('company_id', '=', self.id),
            ('max_date', '>=', date(year, 1, 1)),
            ('max_date', '<=', date(year, 12, 31)),
        ])
        cashed = {}
        for partial in partials:
            for line in (partial.debit_move_id, partial.credit_move_id):
                move = line.move_id
                if move.move_type not in ('out_invoice', 'out_refund'):
                    continue
                if line.account_id.account_type != 'asset_receivable':
                    continue
                cashed[move] = cashed.get(move, 0.0) + partial.amount
        return cashed

    def _l10n_it_forfettario_cashed_revenue_by_payment(self, year, prior_years_only=False):
        """Criterio corretto: compenso riscosso nell'anno secondo le riconciliazioni.

        Con ``prior_years_only`` restituisce la sola quota che arriva da fatture
        datate prima dell'anno: è già dentro il totale, serve a mostrarla a parte.
        """
        self.ensure_one()
        total = 0.0
        for move, paid in self._l10n_it_forfettario_cashed_amounts(year).items():
            if prior_years_only and (move.invoice_date or move.date).year >= year:
                continue
            move_total = abs(move.amount_total_signed) or abs(move.amount_total)
            if not move_total:
                continue
            # Quota di compenso corrispondente a quanto incassato, bollo escluso
            ratio = min(1.0, paid / move_total)
            total += move.l10n_it_forfettario_taxable_revenue * ratio
        return round(total, 2)

    def _l10n_it_forfettario_cashed_prior_years(self, year):
        """Parte dell'incassato dell'anno che viene da fatture di anni precedenti.

        Con il criterio per data documento è zero per costruzione: lì contano
        solo le fatture datate nell'anno.
        """
        self.ensure_one()
        if self.l10n_it_forfettario_cash_basis == 'invoice_date':
            return 0.0
        return self._l10n_it_forfettario_cashed_revenue_by_payment(
            year, prior_years_only=True)

    def _l10n_it_forfettario_open_invoiced(self, year):
        """Fatturato emesso ma non ancora incassato (entrata prevista)."""
        self.ensure_one()
        moves = self.env['account.move'].search([
            ('company_id', '=', self.id),
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ('not_paid', 'partial')),
        ] + self._l10n_it_forfettario_year_domain(year))
        total = 0.0
        for move in moves:
            if not move.amount_total:
                continue
            # Quota di compenso ancora da incassare, al netto della marca da bollo
            ratio = abs(move.amount_residual) / abs(move.amount_total)
            total += move.l10n_it_forfettario_taxable_revenue * ratio
        return round(total, 2)

    def _l10n_it_forfettario_forecast_revenue(self, year):
        """Composizione delle entrate previste dell'anno.

        Punto unico di verità per dashboard e simulatore: incassato, fatturato
        ancora aperto e lavori non ancora fatturati (nominale e ponderato).
        """
        self.ensure_one()
        Expected = self.env['l10n_it_forfettario.expected.revenue']
        expected = Expected.search(Expected._get_year_domain(self, year))
        cashed = self._l10n_it_forfettario_cashed_revenue(year)
        invoiced_open = self._l10n_it_forfettario_open_invoiced(year)
        unbilled = round(sum(expected.mapped('amount')), 2)
        unbilled_weighted = round(sum(expected.mapped('amount_weighted')), 2)
        return {
            'cashed': cashed,
            'invoiced_open': invoiced_open,
            'unbilled': unbilled,
            'unbilled_weighted': unbilled_weighted,
            'unbilled_count': len(expected),
            'total': round(cashed + invoiced_open + unbilled_weighted, 2),
        }

    def _l10n_it_forfettario_open_bills(self, year):
        """Fatture fornitore ancora da pagare: uscite previste non fiscali."""
        self.ensure_one()
        moves = self.env['account.move'].search([
            ('company_id', '=', self.id),
            ('move_type', 'in', ('in_invoice', 'in_refund')),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ('not_paid', 'partial')),
        ] + self._l10n_it_forfettario_year_domain(year))
        total = 0.0
        for move in moves:
            sign = -1 if move.move_type == 'in_refund' else 1
            total += sign * abs(move.amount_residual)
        return round(total, 2)

    def _l10n_it_forfettario_inps_paid(self, year):
        """Contributi INPS effettivamente versati nell'anno solare.

        Si basa sulle scadenze marcate come pagate: è la sola traccia che il
        modulo ha di un versamento, dato che l'F24 non passa da qui.
        """
        self.ensure_one()
        deadlines = self.env['l10n_it_forfettario.tax.deadline'].search([
            ('company_id', '=', self.id),
            ('state', '=', 'paid'),
            ('tax_type', 'in', ('inps_saldo', 'inps_acconto_1', 'inps_acconto_2', 'inps_fisso')),
            ('payment_date', '>=', date(year, 1, 1)),
            ('payment_date', '<=', date(year, 12, 31)),
        ])
        return round(sum(deadlines.mapped('amount_paid')), 2)

    def _l10n_it_forfettario_deduction_amount(self, year):
        """Contributi deducibili secondo il criterio configurato.

        ``None`` significa "usa il maturato", cioè il default della formula.
        """
        self.ensure_one()
        if self.l10n_it_forfettario_deduction_basis == 'versato':
            return self._l10n_it_forfettario_inps_paid(year)
        return None

    def _l10n_it_forfettario_journal_balance(self, journals):
        """Saldo contabile dei conti predefiniti dei registri indicati."""
        self.ensure_one()
        accounts = journals.mapped('default_account_id')
        if not accounts:
            return 0.0
        groups = self.env['account.move.line']._read_group(
            [
                ('company_id', '=', self.id),
                ('account_id', 'in', accounts.ids),
                ('parent_state', '=', 'posted'),
            ],
            aggregates=['balance:sum'],
        )
        return round(groups[0][0] or 0.0, 2) if groups else 0.0

    def _l10n_it_forfettario_liquidity(self):
        """Saldo complessivo dei conti di liquidità (banca e cassa)."""
        self.ensure_one()
        journals = self.env['account.journal'].search([
            ('company_id', '=', self.id),
            ('type', 'in', ('bank', 'cash')),
        ])
        return self._l10n_it_forfettario_journal_balance(journals)

    def _l10n_it_forfettario_salvadanaio_balance(self):
        """Saldo del solo conto dedicato all'accantonamento fiscale.

        Zero se il registro non è configurato: in quel caso la copertura si
        misura sulla liquidità complessiva.
        """
        self.ensure_one()
        journal = self.l10n_it_forfettario_salvadanaio_journal_id
        if not journal:
            return 0.0
        return self._l10n_it_forfettario_journal_balance(journal)

    def _l10n_it_forfettario_invoiced_revenue(self, year, exclude_move_ids=None):
        """Compenso fatturato nell'anno, a prescindere dall'incasso.

        Serve al controllo della soglia degli 85.000 €, che si misura sui
        ricavi percepiti ma va sorvegliata già in fase di emissione.
        """
        self.ensure_one()
        domain = [
            ('company_id', '=', self.id),
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('state', '=', 'posted'),
        ] + self._l10n_it_forfettario_year_domain(year)
        if exclude_move_ids:
            domain.append(('id', 'not in', list(exclude_move_ids)))
        moves = self.env['account.move'].search(domain)
        return round(sum(moves.mapped('l10n_it_forfettario_taxable_revenue')), 2)

    def _l10n_it_forfettario_reverse_charge_bills(self, year, kind=None, area=None,
                                                  only_flagged=True):
        """Fatture fornitore dell'anno rilevanti per il reverse charge."""
        self.ensure_one()
        domain = [
            ('company_id', '=', self.id),
            ('move_type', 'in', ('in_invoice', 'in_refund')),
            ('state', '=', 'posted'),
        ] + self._l10n_it_forfettario_year_domain(year)
        if only_flagged:
            domain.append(('l10n_it_forfettario_reverse_charge', '=', True))
        if kind:
            domain.append(('l10n_it_forfettario_rc_kind', '=', kind))
        if area:
            domain.append(('l10n_it_forfettario_rc_area', '=', area))
        return self.env['account.move'].search(domain)

    def _l10n_it_forfettario_reverse_charge_vat(self, year):
        """IVA da versare per reverse charge sugli acquisti esteri dell'anno.

        Il forfettario integra la fattura estera ma non può detrarre l'imposta:
        l'intero importo è un'uscita di cassa.
        """
        self.ensure_one()
        bills = self._l10n_it_forfettario_reverse_charge_bills(year)
        return round(sum(bills.mapped('l10n_it_forfettario_rc_vat_amount')), 2)

    def _l10n_it_forfettario_intra_eu_goods(self, year):
        """Acquisti intra-UE di beni dell'anno, per la soglia dei 10.000 €.

        Si contano a prescindere dal flag di reverse charge: sotto soglia
        l'operazione resta tassata all'origine, ma il cumulato va sorvegliato.
        """
        self.ensure_one()
        bills = self._l10n_it_forfettario_reverse_charge_bills(
            year, kind='goods', area='eu', only_flagged=False)
        return round(sum(bills.mapped('l10n_it_forfettario_rc_base')), 2)

    def _l10n_it_forfettario_startup_info(self, year):
        """Stato dell'aliquota agevolata al 5% per l'anno indicato.

        Ritorna ``last_year`` (ultimo anno agevolato), ``is_last_year`` e
        ``expired`` (agevolazione scaduta ma aliquota ancora impostata al 5%).
        """
        self.ensure_one()
        start = self.l10n_it_forfettario_data_inizio_attivita
        if not start:
            return {'last_year': 0, 'is_last_year': False, 'expired': False}
        last_year = start.year + STARTUP_RATE_YEARS - 1
        uses_startup_rate = self.l10n_it_forfettario_imposta_rate == '5'
        return {
            'last_year': last_year,
            'is_last_year': uses_startup_rate and year == last_year,
            'expired': uses_startup_rate and year > last_year,
        }
