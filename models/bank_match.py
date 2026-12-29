# -*- coding: utf-8 -*-

import re
from datetime import date, datetime, timedelta
from itertools import combinations

from markupsafe import Markup, escape

from odoo import models, fields, _
from odoo.exceptions import UserError
from odoo.tools.misc import format_date, formatLang

# Un F24 somma più scadenze: oltre questa dimensione la ricerca delle
# combinazioni non è più istantanea e l'abbinamento diventa poco credibile
MATCH_MAX_DEADLINES = 6
MATCH_MAX_CANDIDATES = 18
# Each line tries many combinations: a whole pasted statement would keep the server busy
MATCH_MAX_LINES = 200
# Un versamento può arrivare molto dopo la scadenza (ravvedimento) ma poco prima
MATCH_DAYS_AFTER = 400
MATCH_DAYS_BEFORE = 45


def parse_amount(text):
    """Importo da un estratto: accetta 1.234,56 e 1234.56, con o senza segno."""
    text = re.sub(r"[^0-9,.\-]", '', text or '')
    if not re.search(r'\d', text):
        return None
    if ',' in text:
        text = text.replace('.', '').replace(',', '.')
    try:
        return abs(float(text))
    except ValueError:
        return None


def parse_date(text):
    text = (text or '').strip()
    for pattern in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d.%m.%Y', '%d/%m/%y'):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


class BankMatch(models.TransientModel):
    """Chiude le scadenze a partire dagli addebiti F24 dell'estratto conto.

    L'F24 esce dal conto come un addebito unico che somma più tributi: qui si
    cerca, fra le scadenze aperte, il gruppo la cui somma coincide con l'addebito.
    """
    _name = 'l10n_it_forfettario.bank.match'
    _description = 'Abbinamento Versamenti F24 da Estratto Conto'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    statement_text = fields.Text(
        string="Addebiti F24",
        help="Una riga per addebito: data; importo; descrizione. Si possono "
             "incollare le righe dell'estratto conto o di un foglio di calcolo.")
    result = fields.Html(string="Esito", readonly=True)

    def _parse_movements(self):
        """Righe valide come (data, importo, descrizione) e righe scartate."""
        movements, rejected = [], []
        for raw in (self.statement_text or '').splitlines():
            line = raw.strip()
            if not line:
                continue
            parts = [part.strip() for part in re.split(r'[;\t]', line)]
            when = parse_date(parts[0]) if parts else None
            amount = parse_amount(parts[1]) if len(parts) > 1 else None
            if not when or not amount:
                rejected.append(line)
                continue
            if len(movements) >= MATCH_MAX_LINES:
                raise UserError(_(
                    "Troppi addebiti in una volta: il limite è %s. Incolla solo quelli degli F24."
                ) % MATCH_MAX_LINES)
            movements.append((when, round(amount, 2), ' '.join(parts[2:]).strip()))
        return sorted(movements), rejected

    def _match(self):
        """Abbina ogni addebito a un gruppo di scadenze aperte di pari importo."""
        self.ensure_one()
        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        movements, rejected = self._parse_movements()
        available = Deadline.search([
            ('company_id', '=', self.company_id.id),
            ('state', '=', 'confirmed'),
        ])
        matches, unmatched = [], []
        for when, amount, description in movements:
            candidates = available.filtered(
                lambda d: when - timedelta(days=MATCH_DAYS_AFTER) <= d.date_due
                <= when + timedelta(days=MATCH_DAYS_BEFORE)
            ).sorted(lambda d: abs((d.date_due - when).days))[:MATCH_MAX_CANDIDATES]
            found = Deadline.browse()
            for size in range(1, min(MATCH_MAX_DEADLINES, len(candidates)) + 1):
                options = [
                    combo for combo in combinations(candidates, size)
                    if abs(sum(d.amount_residual for d in combo) - amount) < 0.005]
                if options:
                    # a parità di numero, le scadenze più vicine alla data dell'addebito
                    best = min(options, key=lambda combo: sum(
                        abs((d.date_due - when).days) for d in combo))
                    found = Deadline.browse([d.id for d in best])
                    break
            if found:
                matches.append((when, amount, description, found))
                available -= found
            else:
                unmatched.append((when, amount, description))
        return matches, unmatched, rejected

    def _render_result(self, matches, unmatched, rejected, applied):
        currency = self.company_id.currency_id

        def money(amount):
            return formatLang(self.env, amount, currency_obj=currency)

        def day(when):
            return format_date(self.env, when)

        parts = []
        if matches:
            title = _("Scadenze chiuse") if applied else _("Abbinamenti trovati")
            rows = Markup().join(
                Markup("<tr><td>%s</td><td class='text-end'>%s</td><td>%s</td></tr>") % (
                    day(when), money(amount),
                    Markup("<br/>").join(escape(d.name) for d in found))
                for when, amount, _description, found in matches)
            parts.append(Markup(
                "<h4>%s</h4><table class='table table-sm'><thead><tr><th>Addebito</th>"
                "<th class='text-end'>Importo</th><th>Scadenze</th></tr></thead>"
                "<tbody>%s</tbody></table>") % (title, rows))
        if unmatched:
            rows = Markup().join(
                Markup("<li>%s — %s — %s</li>") % (day(when), money(amount), description)
                for when, amount, description in unmatched)
            parts.append(Markup("<h4>%s</h4><ul>%s</ul>") % (
                _("Addebiti senza scadenze di pari importo"), rows))
        if rejected:
            rows = Markup().join(Markup("<li>%s</li>") % line for line in rejected)
            parts.append(Markup("<h4>%s</h4><ul>%s</ul>") % (
                _("Righe non lette (servono data e importo)"), rows))
        return Markup().join(parts) or Markup("<p>%s</p>") % _("Nessun addebito da abbinare.")

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _("Abbina Versamenti alla Banca"),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_preview(self):
        self.ensure_one()
        if not (self.statement_text or '').strip():
            raise UserError(_("Incolla almeno un addebito: data; importo; descrizione."))
        self.result = self._render_result(*self._match(), applied=False)
        return self._reopen()

    def action_apply(self):
        """Segna pagate le scadenze abbinate, con data e causale dell'addebito."""
        self.ensure_one()
        matches, unmatched, rejected = self._match()
        for when, _amount, description, found in matches:
            for deadline in found:
                vals = {
                    'state': 'paid',
                    'amount_paid': deadline.amount,
                    'payment_date': when,
                }
                if description and not deadline.payment_ref:
                    vals['payment_ref'] = description[:120]
                deadline.write(vals)
        self.result = self._render_result(matches, unmatched, rejected, applied=True)
        self.statement_text = False
        return self._reopen()
