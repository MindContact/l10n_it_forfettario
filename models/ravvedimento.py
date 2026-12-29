# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo import models, fields, api, _
from odoo.exceptions import UserError

# Tasso di interesse legale per anno (art. 1284 c.c., decreto MEF di dicembre).
# Valori di partenza: quelli in uso stanno nella tabella
# ``l10n_it_forfettario.legal.interest``, aggiornabile da menu.
LEGAL_INTEREST = {
    2019: 0.8, 2020: 0.05, 2021: 0.01, 2022: 1.25,
    2023: 5.0, 2024: 2.5, 2025: 2.0, 2026: 1.6,
}
# Dal 1° settembre 2024 (D.Lgs. 87/2024) la sanzione per omesso versamento è il
# 25% (12,5% entro 90 giorni); prima era il 30% (15%).
SANZIONE_REFORM_DATE = date(2024, 9, 1)
# Tributi per cui il ravvedimento operoso non esiste: i contributi INPS seguono
# le sanzioni civili calcolate dall'istituto.
NO_RAVVEDIMENTO_TYPES = ('inps_saldo', 'inps_acconto_1', 'inps_acconto_2', 'inps_fisso')
# Codici tributo F24 dell'imposta sostitutiva dei forfettari
CODICI_TRIBUTO = {
    'imposta_saldo': '1792',
    'imposta_acconto_1': '1790',
    'imposta_acconto_2': '1791',
}
CODICE_SANZIONE = '8913'
CODICE_INTERESSI = '1992'


# Festività nazionali a data fissa (giorno, mese); il lunedì dell'Angelo si calcola
FIXED_HOLIDAYS = (
    (1, 1), (6, 1), (25, 4), (1, 5), (2, 6), (15, 8), (1, 11), (8, 12), (25, 12), (26, 12),
)


def easter_monday(year):
    """Lunedì dell'Angelo (algoritmo gregoriano anonimo)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    j, k = c // 4, c % 4
    m = (a + 11 * h) // 319
    r = (2 * e + 2 * j - k - h + m + 32) % 7
    month = (h - m + r + 90) // 25
    day = (h - m + r + month + 19) % 32
    return date(year, month, day) + timedelta(days=1)


def is_business_day(day):
    return (day.weekday() < 5
            and (day.day, day.month) not in FIXED_HOLIDAYS
            and day != easter_monday(day.year))


def next_business_day(day):
    """Un termine che cade di sabato o in un giorno festivo slitta al primo
    giorno lavorativo successivo (art. 7 D.L. 70/2011)."""
    while not is_business_day(day):
        day += timedelta(days=1)
    return day


def fiscal_due_date(day):
    """Data effettiva di un versamento con termine di legge ``day``.

    I versamenti che scadono dal 1° al 20 agosto si possono eseguire entro il
    20 agosto senza maggiorazione (art. 37 c. 11-bis D.L. 223/2006); poi vale
    lo slittamento al primo giorno lavorativo.
    """
    if day.month == 8 and day.day < 20:
        day = day.replace(day=20)
    return next_business_day(day)


def legal_interest(amount, date_from, date_to, rates=None):
    """Interessi legali maturati giorno per giorno, col tasso di ciascun anno.

    ``rates`` è la tabella anno → tasso (di norma quella registrata nel
    database); un anno assente usa l'ultimo tasso noto.
    """
    if not amount or not date_from or not date_to or date_to <= date_from:
        return 0.0
    rates = rates or LEGAL_INTEREST
    total = 0.0
    for year in range(date_from.year, date_to.year + 1):
        # giorni di ritardo che cadono in quell'anno: dal giorno dopo la scadenza
        start = max(date_from, date(year - 1, 12, 31))
        end = min(date_to, date(year, 12, 31))
        days = (end - start).days
        if days > 0:
            known = [y for y in rates if y <= year] or list(rates)
            rate = rates.get(year, rates[max(known)])
            total += amount * rate / 100.0 * days / 365.0
    return round(total, 2)


def sanction_rate(date_due, payment_date):
    """Sanzione ridotta da ravvedimento, in percentuale dell'imposta non versata."""
    days = (payment_date - date_due).days
    if days <= 0:
        return 0.0
    reformed = date_due >= SANZIONE_REFORM_DATE
    base = 25.0 if reformed else 30.0
    # Entro il termine della dichiarazione dell'anno della violazione (31 ottobre
    # dell'anno dopo) la riduzione è a 1/8; oltre, a 1/7
    declaration = date(date_due.year + 1, 10, 31)
    if days <= 14:
        # sprint: 1/10 della sanzione giornaliera (metà sanzione divisa per 15)
        return round(base / 2.0 / 15.0 / 10.0 * days, 4)
    if days <= 30:
        return round(base / 2.0 / 10.0, 4)
    if days <= 90:
        return round(base / 2.0 / 9.0, 4)
    if payment_date <= declaration:
        return round(base / 8.0, 4)
    if reformed or payment_date <= date(date_due.year + 2, 10, 31):
        return round(base / 7.0, 4)
    return round(base / 6.0, 4)


class Ravvedimento(models.TransientModel):
    """Calcola sanzione ridotta e interessi di un versamento in ritardo."""
    _name = 'l10n_it_forfettario.ravvedimento'
    _description = 'Ravvedimento Operoso'

    deadline_id = fields.Many2one(
        'l10n_it_forfettario.tax.deadline', string="Scadenza", required=True,
        ondelete='cascade')
    company_id = fields.Many2one(related='deadline_id.company_id')
    currency_id = fields.Many2one(related='deadline_id.currency_id')
    tax_amount = fields.Monetary(
        string="Imposta Versata in Ritardo", required=True,
        help="Importo del tributo non versato alla scadenza.")
    date_due = fields.Date(
        string="Scadenza Originaria", required=True,
        help="Termine di legge del versamento, già spostato al lunedì se cadeva "
             "nel fine settimana. Correggilo in caso di proroga.")
    payment_date = fields.Date(
        string="Data del Versamento", required=True, default=fields.Date.context_today)
    days_late = fields.Integer(string="Giorni di Ritardo", compute='_compute_days_late')
    not_applicable = fields.Boolean(compute='_compute_days_late')
    sanction_rate = fields.Float(
        string="Sanzione Ridotta (%)", digits=(6, 4),
        compute='_compute_amounts', store=True, readonly=False)
    sanction_amount = fields.Monetary(
        string="Sanzione", compute='_compute_sanction_amount', store=True, readonly=False)
    interest_amount = fields.Monetary(
        string="Interessi Legali", compute='_compute_amounts', store=True, readonly=False)
    total_amount = fields.Monetary(string="Sanzione + Interessi", compute='_compute_total')
    f24_hint = fields.Char(string="Codici Tributo F24", compute='_compute_total')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        deadline = self.env['l10n_it_forfettario.tax.deadline'].browse(
            values.get('deadline_id') or self.env.context.get('default_deadline_id'))
        if deadline:
            values.setdefault('tax_amount', deadline.amount)
            values.setdefault('date_due', fiscal_due_date(deadline.date_due))
            if deadline.payment_date:
                values['payment_date'] = deadline.payment_date
        return values

    @api.depends('date_due', 'payment_date', 'deadline_id')
    def _compute_days_late(self):
        for wizard in self:
            wizard.days_late = max(0, (wizard.payment_date - wizard.date_due).days) \
                if wizard.date_due and wizard.payment_date else 0
            wizard.not_applicable = wizard.deadline_id.tax_type in NO_RAVVEDIMENTO_TYPES

    @api.depends('tax_amount', 'date_due', 'payment_date')
    def _compute_amounts(self):
        for wizard in self:
            if not wizard.date_due or not wizard.payment_date:
                wizard.sanction_rate = 0.0
                wizard.interest_amount = 0.0
                continue
            wizard.sanction_rate = sanction_rate(wizard.date_due, wizard.payment_date)
            wizard.interest_amount = legal_interest(
                wizard.tax_amount, wizard.date_due, wizard.payment_date,
                rates=self.env['l10n_it_forfettario.legal.interest']._rates())

    @api.depends('tax_amount', 'sanction_rate')
    def _compute_sanction_amount(self):
        for wizard in self:
            wizard.sanction_amount = round(
                (wizard.tax_amount or 0.0) * wizard.sanction_rate / 100.0, 2)

    @api.depends('sanction_amount', 'interest_amount', 'deadline_id')
    def _compute_total(self):
        for wizard in self:
            wizard.total_amount = round(wizard.sanction_amount + wizard.interest_amount, 2)
            code = CODICI_TRIBUTO.get(wizard.deadline_id.tax_type)
            wizard.f24_hint = _(
                "Imposta %(tax)s, sanzione %(s)s, interessi %(i)s",
                tax=code, s=CODICE_SANZIONE, i=CODICE_INTERESSI) if code else False

    def action_apply(self):
        """Registra sanzione e interessi come scadenza a sé, da versare con l'imposta."""
        self.ensure_one()
        if self.not_applicable:
            raise UserError(_(
                "Il ravvedimento operoso non si applica ai contributi INPS: sanzioni "
                "e interessi li calcola l'istituto."))
        if self.days_late <= 0:
            raise UserError(_("Il versamento non è in ritardo: non c'è nulla da ravvedere."))
        deadline = self.deadline_id
        note = _(
            "Ravvedimento di %(tax)s € scaduti il %(due)s e versati il %(paid)s "
            "(%(days)s giorni di ritardo): sanzione %(rate)s%% = %(sanction)s €, "
            "interessi legali %(interest)s €.",
            tax=self.tax_amount, due=self.date_due, paid=self.payment_date,
            days=self.days_late, rate=self.sanction_rate,
            sanction=self.sanction_amount, interest=self.interest_amount)
        if self.f24_hint:
            note += " " + _("Codici tributo F24: %s.") % self.f24_hint
        ravvedimento = deadline.create({
            'name': _("Ravvedimento %s: sanzioni e interessi") % deadline.name,
            'company_id': deadline.company_id.id,
            'year': deadline.year,
            'tax_type': 'ravvedimento',
            'date_due': self.payment_date,
            'amount': self.total_amount,
            'note': note,
            'state': 'confirmed',
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _("Ravvedimento"),
            'res_model': deadline._name,
            'res_id': ravvedimento.id,
            'view_mode': 'form',
            'target': 'current',
        }
