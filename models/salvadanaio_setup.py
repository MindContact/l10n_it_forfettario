from odoo import models, fields, _
from odoo.exceptions import AccessError, UserError


class SalvadanaioSetup(models.TransientModel):
    """Sceglie il conto salvadanaio senza passare dalle Impostazioni generali.

    Le Impostazioni di Odoo sono riservate agli amministratori di sistema, ma
    quale conto tenere per le tasse è una scelta di chi tiene la contabilità.
    """
    _name = 'l10n_it_forfettario.salvadanaio.setup'
    _description = 'Imposta il Conto Salvadanaio Fiscale'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    journal_id = fields.Many2one(
        'account.journal', string="Conto Salvadanaio", required=True,
        domain="[('type', '=', 'bank'), ('company_id', '=', company_id)]",
        default=lambda self: self.env.company.l10n_it_forfettario_salvadanaio_journal_id,
        help="Registro di tipo Banca del conto dove tieni i soldi delle tasse. "
             "Se non esiste ancora, scrivi il nome e scegli «Crea e modifica».")
    opening_amount = fields.Monetary(
        string="Soldi già sul Conto",
        help="Quanto c'è già sul conto delle tasse. Lascia zero se è vuoto "
             "o se il saldo è già registrato in Odoo.")
    source_journal_id = fields.Many2one(
        'account.journal', string="Arrivati da",
        domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id), "
               "('id', '!=', journal_id)]",
        help="Il conto da cui hai spostato quei soldi.")
    opening_date = fields.Date(
        string="Data", default=fields.Date.context_today,
        help="Data in cui i soldi sono stati spostati.")

    def action_apply(self):
        self.ensure_one()
        if not self.env.user.has_group('account.group_account_manager'):
            raise AccessError(_(
                "Il conto salvadanaio lo sceglie chi amministra la contabilità."))
        # The company and the journals come from the client: the write below runs
        # with elevated rights, so they are checked here and not only in the view.
        if self.company_id not in self.env.companies:
            raise AccessError(_("Non puoi impostare il conto salvadanaio di un'altra azienda."))
        if (self.journal_id | self.source_journal_id).company_id != self.company_id:
            raise UserError(_("Il registro scelto appartiene a un'altra azienda."))
        if self.journal_id.type != 'bank':
            raise UserError(_("Il conto salvadanaio deve essere un registro di tipo Banca."))
        if self.opening_amount < 0:
            raise UserError(_("I soldi già sul conto non possono essere negativi."))
        if self.opening_amount and not self.source_journal_id:
            raise UserError(_(
                "Indica da quale conto sono arrivati i soldi già presenti sul salvadanaio."))

        # sudo: il campo sta su res.company, che l'utente contabile non scrive
        self.company_id.sudo().l10n_it_forfettario_salvadanaio_journal_id = self.journal_id

        if not self.opening_amount:
            return {'type': 'ir.actions.act_window_close'}
        transfer = self.env['l10n_it_forfettario.set.aside'].create({
            'company_id': self.company_id.id,
            'amount': self.opening_amount,
            'date': self.opening_date or fields.Date.context_today(self),
            'journal_source_id': self.source_journal_id.id,
            'journal_dest_id': self.journal_id.id,
            'reference': _("Saldo iniziale del conto salvadanaio"),
        })
        return transfer.action_create_move()
