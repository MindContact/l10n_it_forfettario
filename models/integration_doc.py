# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

# Tipi documento dell'Agenzia delle Entrate per l'integrazione delle fatture estere
TD_SERVIZI = 'TD17'          # acquisto di servizi dall'estero (UE ed extra-UE)
TD_BENI_INTRA_UE = 'TD18'    # acquisto di beni intracomunitari
TD_BENI_ART17 = 'TD19'       # acquisto di beni già presenti in Italia da soggetto estero


class IntegrationDoc(models.Model):
    """Documento di integrazione di una fattura estera in reverse charge.

    **Ambito.** Il modulo produce il documento come promemoria stampabile: i
    dati sono quelli da riportare nell'integrazione elettronica. Non genera il
    file XML né lo trasmette allo SdI — quel passaggio resta al software di
    fatturazione elettronica o al commercialista.
    """
    _name = 'l10n_it_forfettario.integration.doc'
    _description = 'Documento di Integrazione Fattura Estera'
    _order = 'date desc, id desc'

    name = fields.Char(string="Numero", required=True, copy=False, readonly=True,
                       default=lambda self: _('Nuovo'))
    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')

    move_id = fields.Many2one(
        'account.move', string="Fattura Estera", required=True, ondelete='cascade',
        domain="[('move_type', 'in', ('in_invoice', 'in_refund'))]")
    partner_id = fields.Many2one(related='move_id.partner_id', store=True, string="Fornitore")
    supplier_ref = fields.Char(string="Riferimento Fornitore")
    date = fields.Date(string="Data Documento", required=True,
                       default=fields.Date.context_today, index=True)

    document_type = fields.Selection([
        (TD_SERVIZI, 'TD17 — Integrazione/autofattura per acquisto servizi dall\'estero'),
        (TD_BENI_INTRA_UE, 'TD18 — Integrazione per acquisto beni intracomunitari'),
        (TD_BENI_ART17, 'TD19 — Integrazione/autofattura per acquisto di beni in inversione contabile'),
    ], string="Tipo Documento", required=True,
        compute='_compute_document_type', store=True, readonly=False, precompute=True)

    amount_base = fields.Monetary(
        string="Imponibile", currency_field='currency_id',
        compute='_compute_amounts', store=True, readonly=False)
    amount_vat = fields.Monetary(
        string="Imposta", currency_field='currency_id',
        compute='_compute_amounts', store=True, readonly=False)

    state = fields.Selection([
        ('draft', 'Bozza'),
        ('done', 'Emesso'),
    ], string="Stato", default='draft', required=True, index=True)
    note = fields.Text(string="Note")

    _sql_constraints = [
        ('move_uniq', 'unique(move_id)',
         "Esiste già un documento di integrazione per questa fattura."),
    ]

    @api.depends('move_id.l10n_it_forfettario_rc_kind', 'move_id.l10n_it_forfettario_rc_area')
    def _compute_document_type(self):
        """Il tipo documento discende da natura dell'acquisto e area del fornitore."""
        for doc in self:
            kind = doc.move_id.l10n_it_forfettario_rc_kind
            area = doc.move_id.l10n_it_forfettario_rc_area
            if kind == 'goods':
                doc.document_type = TD_BENI_INTRA_UE if area == 'eu' else TD_BENI_ART17
            else:
                doc.document_type = TD_SERVIZI

    @api.depends('move_id.l10n_it_forfettario_rc_base',
                 'move_id.l10n_it_forfettario_rc_vat_amount')
    def _compute_amounts(self):
        for doc in self:
            doc.amount_base = doc.move_id.l10n_it_forfettario_rc_base
            doc.amount_vat = doc.move_id.l10n_it_forfettario_rc_vat_amount

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nuovo')) == _('Nuovo'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'l10n_it_forfettario.integration.doc') or _('Nuovo')
        return super().create(vals_list)

    def action_confirm(self):
        for doc in self:
            if not doc.amount_vat:
                raise UserError(_(
                    "Il documento «%s» non ha imposta da integrare: verificare "
                    "il flag di reverse charge sulla fattura estera.") % doc.name)
        self.write({'state': 'done'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_print(self):
        self.ensure_one()
        return self.env.ref(
            'l10n_it_forfettario.action_report_forfettario_integration').report_action(
                self, config=False)

    def action_open_move(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.move_id.id,
            'view_mode': 'form',
            'target': 'current',
        }
