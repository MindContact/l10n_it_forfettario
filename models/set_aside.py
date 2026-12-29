# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class SetAside(models.TransientModel):
    _name = 'l10n_it_forfettario.set.aside'
    _description = 'Accantonamento sul Salvadanaio Fiscale'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')

    date = fields.Date(string="Data", required=True, default=fields.Date.context_today)
    amount = fields.Monetary(string="Importo da Accantonare", required=True)
    reference = fields.Char(string="Causale")

    journal_source_id = fields.Many2one(
        'account.journal', string="Preleva da", required=True,
        domain="[('type', 'in', ('bank', 'cash'))]")
    journal_dest_id = fields.Many2one(
        'account.journal', string="Versa su", required=True,
        default=lambda self: self.env.company.l10n_it_forfettario_salvadanaio_journal_id,
        domain="[('type', 'in', ('bank', 'cash'))]")

    @api.constrains('amount')
    def _check_amount(self):
        for wizard in self:
            if wizard.amount <= 0:
                raise ValidationError(_("L'importo da accantonare deve essere positivo."))

    def action_create_move(self):
        """Crea la registrazione di giroconto verso il salvadanaio, in bozza.

        Resta in bozza di proposito: è un movimento di denaro reale, va
        confermato solo dopo aver eseguito il bonifico.
        """
        self.ensure_one()
        source = self.journal_source_id.default_account_id
        destination = self.journal_dest_id.default_account_id
        if not source or not destination:
            raise UserError(_(
                "Entrambi i registri devono avere un conto predefinito impostato."))
        if source == destination:
            raise UserError(_(
                "Il conto di origine e quello di destinazione coincidono: "
                "il salvadanaio deve essere un conto separato."))

        label = self.reference or _("Accantonamento imposte")
        move = self.env['account.move'].create({
            'move_type': 'entry',
            'journal_id': self.journal_dest_id.id,
            'date': self.date,
            'ref': label,
            'company_id': self.company_id.id,
            'line_ids': [
                (0, 0, {
                    'name': label,
                    'account_id': destination.id,
                    'debit': self.amount,
                    'credit': 0.0,
                }),
                (0, 0, {
                    'name': label,
                    'account_id': source.id,
                    'debit': 0.0,
                    'credit': self.amount,
                }),
            ],
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _("Accantonamento"),
            'res_model': 'account.move',
            'res_id': move.id,
            'view_mode': 'form',
            'target': 'current',
        }
