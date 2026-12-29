# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class ExpectedRevenue(models.Model):
    _name = 'l10n_it_forfettario.expected.revenue'
    _description = 'Lavoro da Fatturare (Entrata Prevista)'
    _order = 'date_expected_payment asc, id asc'

    name = fields.Char(string="Descrizione Lavoro", required=True)
    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', string="Cliente")

    amount = fields.Monetary(string="Compenso Previsto", required=True,
                             help="Imponibile previsto, al netto di eventuali rivalse o bolli.")
    probability = fields.Float(
        string="Probabilità (%)", default=100.0,
        help="Probabilità di incasso. Il Salvadanaio usa l'importo ponderato per le previsioni.")
    amount_weighted = fields.Monetary(
        string="Importo Ponderato", compute='_compute_amount_weighted', store=True)

    date_expected_invoice = fields.Date(
        string="Fatturazione Prevista", default=fields.Date.context_today, required=True)
    date_expected_payment = fields.Date(
        string="Incasso Previsto", required=True, default=fields.Date.context_today,
        help="Data in cui prevedi di incassare. I forfettari tassano per cassa: "
             "è questa data a determinare l'anno d'imposta.")
    payment_term_days = fields.Integer(
        string="Giorni di Pagamento", default=30,
        help="Usato per proporre la data di incasso a partire da quella di fatturazione.")

    year = fields.Integer(
        string="Anno Incasso", compute='_compute_year', store=True, index=True)

    state = fields.Selection([
        ('draft', 'Bozza'),
        ('confirmed', 'Confermato'),
        ('invoiced', 'Fatturato'),
        ('cancelled', 'Annullato'),
    ], string="Stato", default='draft', required=True, index=True)

    invoice_id = fields.Many2one('account.move', string="Fattura", readonly=True, copy=False)
    invoice_payment_state = fields.Selection(
        related='invoice_id.payment_state', string="Stato Pagamento Fattura")
    note = fields.Text(string="Note")

    @api.depends('amount', 'probability')
    def _compute_amount_weighted(self):
        for record in self:
            record.amount_weighted = round(record.amount * (record.probability or 0.0) / 100.0, 2)

    @api.depends('date_expected_payment')
    def _compute_year(self):
        for record in self:
            record.year = record.date_expected_payment.year if record.date_expected_payment else 0

    @api.onchange('date_expected_invoice', 'payment_term_days')
    def _onchange_expected_dates(self):
        for record in self:
            if record.date_expected_invoice:
                record.date_expected_payment = record.date_expected_invoice + timedelta(
                    days=record.payment_term_days or 0)

    @api.constrains('probability')
    def _check_probability(self):
        for record in self:
            if not 0.0 <= record.probability <= 100.0:
                raise ValidationError(_("La probabilità deve essere compresa tra 0 e 100."))

    # ------------------------------------------------------------------
    # Azioni
    # ------------------------------------------------------------------

    def action_confirm(self):
        self.filtered(lambda r: r.state == 'draft').write({'state': 'confirmed'})

    def action_reset_draft(self):
        self.filtered(lambda r: r.state != 'invoiced').write({'state': 'draft'})

    def action_cancel(self):
        self.filtered(lambda r: r.state != 'invoiced').write({'state': 'cancelled'})

    def action_create_invoice(self):
        """Crea una fattura cliente in bozza a partire dal lavoro previsto."""
        moves = self.env['account.move']
        for record in self:
            if record.invoice_id:
                raise UserError(_("Il lavoro «%s» è già collegato a una fattura.") % record.name)
            if not record.partner_id:
                raise UserError(_("Indica il cliente prima di creare la fattura per «%s».") % record.name)
            move = self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': record.partner_id.id,
                'company_id': record.company_id.id,
                'invoice_date': record.date_expected_invoice or fields.Date.context_today(record),
                'invoice_line_ids': [(0, 0, {
                    'name': record.name,
                    'quantity': 1.0,
                    'price_unit': record.amount,
                })],
            })
            record.write({'invoice_id': move.id, 'state': 'invoiced'})
            moves |= move

        if len(moves) == 1:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'account.move',
                'res_id': moves.id,
                'view_mode': 'form',
                'target': 'current',
            }
        return {
            'type': 'ir.actions.act_window',
            'name': _("Fatture Create"),
            'res_model': 'account.move',
            'domain': [('id', 'in', moves.ids)],
            'view_mode': 'list,form',
        }

    def action_open_invoice(self):
        self.ensure_one()
        if not self.invoice_id:
            raise UserError(_("Nessuna fattura collegata."))
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # ------------------------------------------------------------------
    # Helper per la dashboard
    # ------------------------------------------------------------------

    @api.model
    def _get_year_domain(self, company, year):
        """Lavori non ancora fatturati con incasso previsto nell'anno."""
        return [
            ('company_id', '=', company.id),
            ('state', 'in', ('draft', 'confirmed')),
            ('date_expected_payment', '>=', date(year, 1, 1)),
            ('date_expected_payment', '<=', date(year, 12, 31)),
        ]
