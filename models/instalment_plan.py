# -*- coding: utf-8 -*-

from datetime import date

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.misc import format_date, formatLang

from .ravvedimento import fiscal_due_date

# Interesse di rateazione: 4% annuo, calcolato con l'anno commerciale
# (art. 20 D.Lgs. 241/1997). La prima rata non ne paga.
INSTALMENT_INTEREST = 4.0
# Le rate successive scadono il 16 di ogni mese, l'ultima entro il 16 dicembre
INSTALMENT_DAY = 16
SPLITTABLE_TYPES = ('imposta_saldo', 'imposta_acconto_1', 'inps_saldo', 'inps_acconto_1')


def instalment_dates(first, count):
    """Date delle rate: la prima alla scadenza, le altre il 16 dei mesi dopo."""
    dates = [first]
    year, month = first.year, first.month
    if first.day >= INSTALMENT_DAY:
        month += 1
    while len(dates) < count and month <= 12:
        due = date(year, month, INSTALMENT_DAY)
        if month == 8:
            # sospensione feriale: i versamenti di agosto slittano al 20
            due = date(year, 8, 20)
        dates.append(fiscal_due_date(due))
        month += 1
    return dates


def instalment_rate(first, due):
    """Interesse in percentuale maturato fra la prima rata e quella indicata.

    Come nelle tabelle delle istruzioni: la frazione di mese fino al primo 16
    (anno commerciale), poi 0,33% per ogni mese intero.
    """
    months = (due.year - first.year) * 12 + (due.month - first.month)
    if first.day >= INSTALMENT_DAY:
        months -= 1
        days = 30 - min(first.day, 30) + INSTALMENT_DAY
    else:
        days = INSTALMENT_DAY - first.day
    if months < 0:
        return 0.0
    return round(round(days * INSTALMENT_INTEREST / 360.0, 2) + 0.33 * months, 2)


class InstalmentPlan(models.TransientModel):
    """Divide in rate mensili i versamenti di saldo e primo acconto."""
    _name = 'l10n_it_forfettario.instalment.plan'
    _description = 'Rateazione di Saldo e Primo Acconto'

    deadline_ids = fields.Many2many(
        'l10n_it_forfettario.tax.deadline', 'l10n_it_forf_instalment_deadline_rel',
        'plan_id', 'deadline_id', string="Scadenze da Rateizzare", required=True)
    company_id = fields.Many2one(
        'res.company', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    first_date = fields.Date(string="Prima Rata", compute='_compute_plan')
    max_instalments = fields.Integer(string="Rate Possibili", compute='_compute_plan')
    instalments = fields.Integer(string="Numero di Rate", default=2, required=True)
    total_amount = fields.Monetary(string="Totale da Rateizzare", compute='_compute_plan')
    interest_total = fields.Monetary(string="Interessi Totali", compute='_compute_plan')
    preview = fields.Html(string="Piano", compute='_compute_plan')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if self.env.context.get('active_model') == 'l10n_it_forfettario.tax.deadline':
            values['deadline_ids'] = [(6, 0, self.env.context.get('active_ids', []))]
        return values

    def _plan(self):
        """Righe del piano: (numero rata, data, quota capitale, interessi)."""
        self.ensure_one()
        deadlines = self.deadline_ids
        if not deadlines:
            return []
        first = min(deadlines.mapped('date_due'))
        dates = instalment_dates(first, max(1, self.instalments))
        count = len(dates)
        total = sum(deadlines.mapped('amount_residual'))
        share = round(total / count, 2)
        rows = []
        for index, due in enumerate(dates, start=1):
            principal = share if index < count else round(total - share * (count - 1), 2)
            interest = round(principal * instalment_rate(first, due) / 100.0, 2) if index > 1 else 0.0
            rows.append((index, due, principal, interest))
        return rows

    @api.depends('deadline_ids', 'instalments')
    def _compute_plan(self):
        for wizard in self:
            deadlines = wizard.deadline_ids
            wizard.first_date = min(deadlines.mapped('date_due')) if deadlines else False
            wizard.max_instalments = len(instalment_dates(wizard.first_date, 12)) \
                if wizard.first_date else 0
            rows = wizard._plan()
            wizard.total_amount = sum(row[2] for row in rows)
            wizard.interest_total = round(sum(row[3] for row in rows), 2)
            currency = wizard.currency_id
            lines = ''.join(
                '<tr><td>%s/%s</td><td>%s</td><td class="text-end">%s</td>'
                '<td class="text-end">%s</td></tr>' % (
                    index, len(rows), format_date(wizard.env, due),
                    formatLang(wizard.env, principal, currency_obj=currency),
                    formatLang(wizard.env, interest, currency_obj=currency))
                for index, due, principal, interest in rows)
            wizard.preview = (
                '<table class="table table-sm"><thead><tr><th>Rata</th><th>Scadenza</th>'
                '<th class="text-end">Capitale</th><th class="text-end">Interessi</th>'
                '</tr></thead><tbody>%s</tbody></table>' % lines) if rows else False

    def action_apply(self):
        """Sostituisce le scadenze scelte con le rate, più gli interessi di ciascuna."""
        self.ensure_one()
        deadlines = self.deadline_ids
        if any(d.state != 'confirmed' or d.amount_paid for d in deadlines):
            raise UserError(_("Si rateizzano solo scadenze ancora interamente da pagare."))
        if any(d.tax_type not in SPLITTABLE_TYPES for d in deadlines):
            raise UserError(_(
                "Si rateizzano solo saldo e primo acconto di imposta sostitutiva e INPS."))
        if len(set(deadlines.mapped('date_due'))) > 1:
            raise UserError(_("Le scadenze da rateizzare devono avere la stessa data."))
        if self.instalments < 2 or self.instalments > self.max_instalments:
            raise UserError(_(
                "Con la prima rata al %(d)s le rate possono essere da 2 a %(n)s: "
                "l'ultima deve cadere entro il 16 dicembre.",
                d=self.first_date, n=self.max_instalments))

        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        rows = self._plan()
        count = len(rows)
        first = rows[0][1]
        created = Deadline.browse()
        for deadline in deadlines:
            base_name = deadline.name
            # letto prima del ciclo: la prima rata riscrive l'importo della scadenza
            total = deadline.amount
            share = round(total / count, 2)
            for index, due, _principal, _interest in rows:
                amount = share if index < count else round(total - share * (count - 1), 2)
                vals = {
                    'name': _("%(name)s (rata %(k)s/%(n)s)", name=base_name, k=index, n=count),
                    'date_due': due,
                    'amount': amount,
                    # rate decise a mano: una rigenerazione non deve cancellarle
                    'auto_generated': False,
                }
                if index == 1:
                    deadline.write(vals)
                else:
                    created |= deadline.copy(dict(vals, state='confirmed'))
        company = deadlines[0].company_id
        year = deadlines[0].year
        for index, due, principal, interest in rows[1:]:
            if interest <= 0:
                continue
            created |= Deadline.create({
                'name': _("Interessi di rateazione rata %(k)s/%(n)s", k=index, n=count),
                'company_id': company.id,
                'year': year,
                'tax_type': 'interessi',
                'date_due': due,
                'amount': interest,
                'note': _("%(rate)s%% su %(amount)s €: 4%% annuo dal %(first)s.",
                          rate=instalment_rate(first, due), amount=principal, first=first),
                'state': 'confirmed',
            })
        return {
            'type': 'ir.actions.act_window',
            'name': _("Piano di Rateazione"),
            'res_model': Deadline._name,
            'view_mode': 'list,form',
            'domain': [('id', 'in', (deadlines | created).ids)],
        }
