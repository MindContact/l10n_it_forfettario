# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools.misc import format_date


class F24(models.Model):
    """Un modello F24 versato, con la sua quietanza.

    Un F24 esce dalla banca come un addebito solo ma chiude più scadenze
    (saldo, acconto, contributi): qui si tiene il documento una volta e lo si
    collega alle scadenze che copre. Non calcola né genera nulla.
    """
    _name = 'l10n_it_forfettario.f24'
    _description = 'F24 Versato'
    _inherit = ['mail.thread']
    _order = 'payment_date desc, id desc'

    name = fields.Char(string="Descrizione", compute='_compute_name', store=True,
                       readonly=False, precompute=True)
    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    payment_date = fields.Date(string="Data Versamento", required=True,
                               default=fields.Date.context_today, tracking=True)
    amount = fields.Monetary(string="Importo Versato", tracking=True)
    reference = fields.Char(string="Protocollo o Riferimento",
                            help="Protocollo telematico della delega o numero della quietanza.")
    deadline_ids = fields.One2many(
        'l10n_it_forfettario.tax.deadline', 'f24_id', string="Scadenze Coperte")
    amount_deadlines = fields.Monetary(
        string="Totale Scadenze Coperte", compute='_compute_amount_deadlines')
    amount_difference = fields.Monetary(
        string="Differenza", compute='_compute_amount_deadlines',
        help="Importo versato meno il totale delle scadenze collegate: zero quando "
             "l'F24 è spiegato per intero.")
    attachment_ids = fields.Many2many(
        'ir.attachment', 'l10n_it_forfettario_f24_attachment_rel', 'f24_id', 'attachment_id',
        string="Delega e Quietanza")
    attachment_count = fields.Integer(string="File", compute='_compute_attachment_count')
    note = fields.Text(string="Note")

    @api.depends('payment_date')
    def _compute_name(self):
        for f24 in self:
            if not f24.name and f24.payment_date:
                f24.name = _("F24 del %s") % format_date(self.env, f24.payment_date)

    @api.depends('amount', 'deadline_ids.amount_paid', 'deadline_ids.amount')
    def _compute_amount_deadlines(self):
        for f24 in self:
            total = sum(d.amount_paid or d.amount for d in f24.deadline_ids)
            f24.amount_deadlines = round(total, 2)
            f24.amount_difference = round((f24.amount or 0.0) - total, 2)

    @api.depends('attachment_ids')
    def _compute_attachment_count(self):
        for f24 in self:
            f24.attachment_count = len(f24.attachment_ids)

    def _claim_attachments(self):
        """I file caricati dal form nascono senza record: vanno legati all'F24,
        altrimenti li vede solo chi li ha caricati."""
        for f24 in self:
            # Only files uploaded by this user and not yet bound to a record: the
            # write runs with elevated rights and must not hand over someone else's file
            f24.attachment_ids.sudo().filtered(
                lambda a: not a.res_id and a.create_uid == self.env.user
                and a.res_model in (False, self._name)
            ).write({'res_model': self._name, 'res_id': f24.id})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._claim_attachments()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'attachment_ids' in vals:
            self._claim_attachments()
        return res
