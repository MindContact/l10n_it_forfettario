# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class DeadlinePayment(models.TransientModel):
    """Collega un movimento bancario già registrato a una scadenza fiscale.

    L'F24 esce dal conto come un normale pagamento: il modulo non lo genera,
    ma può riconoscerlo e chiudere la scadenza corrispondente, così lo stato
    dello scadenziario resta vero senza doppie digitazioni.
    """
    _name = 'l10n_it_forfettario.deadline.payment'
    _description = 'Registrazione Versamento da Movimento Bancario'

    deadline_id = fields.Many2one(
        'l10n_it_forfettario.tax.deadline', string="Scadenza", required=True,
        ondelete='cascade')
    company_id = fields.Many2one(related='deadline_id.company_id')
    currency_id = fields.Many2one(related='deadline_id.currency_id')
    amount_residual = fields.Monetary(related='deadline_id.amount_residual')

    candidate_line_ids = fields.Many2many(
        'account.move.line', string="Movimenti Compatibili",
        compute='_compute_candidate_line_ids')
    move_line_id = fields.Many2one(
        'account.move.line', string="Movimento Bancario",
        domain="[('id', 'in', candidate_line_ids)]",
        help="Uscita di banca o cassa che corrisponde a questo versamento.")

    amount = fields.Monetary(string="Importo Versato", required=True)
    payment_date = fields.Date(string="Data Versamento", required=True,
                               default=fields.Date.context_today)
    payment_ref = fields.Char(string="Riferimento F24")

    # Senza un movimento di banca già registrato, il versamento si può
    # scrivere in contabilità da qui: così il saldo del conto resta vero
    register_move = fields.Boolean(
        string="Registra l'Uscita in Contabilità",
        default=lambda self: bool(
            self.env.company.l10n_it_forfettario_salvadanaio_journal_id),
        help="Crea la registrazione del pagamento sul conto scelto. Da non usare "
             "se importi l'estratto conto: lì l'uscita arriva già dalla banca.")
    journal_id = fields.Many2one(
        'account.journal', string="Pagato dal Conto",
        domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]",
        default=lambda self: self.env.company.l10n_it_forfettario_salvadanaio_journal_id)
    account_id = fields.Many2one(
        'account.account', string="Conto Imposte e Contributi",
        domain="[('deprecated', '=', False), ('account_type', 'not in', "
               "('asset_cash', 'liability_credit_card', 'asset_receivable', 'liability_payable'))]",
        default=lambda self: self.env.company.l10n_it_forfettario_tax_account_id,
        help="Contropartita del versamento. La scelta viene ricordata per i prossimi.")

    @api.depends('deadline_id')
    def _compute_candidate_line_ids(self):
        for wizard in self:
            wizard.candidate_line_ids = wizard.deadline_id._find_candidate_payments()

    @api.onchange('move_line_id')
    def _onchange_move_line_id(self):
        """Il movimento scelto propone importo, data e riferimento."""
        for wizard in self:
            line = wizard.move_line_id
            if not line:
                continue
            wizard.amount = min(abs(line.balance), wizard.amount_residual or abs(line.balance))
            wizard.payment_date = line.date
            wizard.payment_ref = wizard.payment_ref or line.move_id.ref or line.move_id.name

    def action_apply(self):
        """Registra il versamento sulla scadenza."""
        self.ensure_one()
        if self.amount <= 0:
            raise UserError(_("L'importo versato deve essere positivo."))

        deadline = self.deadline_id
        vals = {
            'amount_paid': deadline.amount_paid + self.amount,
            'payment_date': self.payment_date,
        }
        if self.payment_ref:
            vals['payment_ref'] = self.payment_ref
        if self.move_line_id:
            vals['move_id'] = self.move_line_id.move_id.id
        elif self.register_move:
            vals['move_id'] = self._create_payment_move().id
        # Solo a copertura raggiunta la scadenza si chiude: i versamenti
        # parziali restano aperti per il residuo
        if vals['amount_paid'] >= deadline.amount:
            vals['state'] = 'paid'
        deadline.write(vals)
        return {'type': 'ir.actions.act_window_close'}

    def _create_payment_move(self):
        """Registrazione dell'F24 pagato: esce dal conto, entra nel conto imposte."""
        self.ensure_one()
        liquidity = self.journal_id.default_account_id
        if not self.journal_id or not liquidity:
            raise UserError(_(
                "Scegli il conto da cui è stato pagato l'F24 (un registro di banca "
                "o cassa con il suo conto predefinito)."))
        if not self.account_id:
            raise UserError(_(
                "Scegli il conto imposte e contributi da usare come contropartita, "
                "oppure togli la spunta per registrare solo importo e data."))
        deadline = self.deadline_id
        label = " - ".join(filter(None, [deadline.name, self.payment_ref]))
        move = self.env['account.move'].create({
            'move_type': 'entry',
            'journal_id': self.journal_id.id,
            'date': self.payment_date,
            'ref': label,
            'company_id': deadline.company_id.id,
            'line_ids': [
                (0, 0, {'name': label, 'account_id': self.account_id.id,
                        'debit': self.amount, 'credit': 0.0}),
                (0, 0, {'name': label, 'account_id': liquidity.id,
                        'debit': 0.0, 'credit': self.amount}),
            ],
        })
        move.action_post()
        company = deadline.company_id
        # Changing the company default is a configuration choice: only managers
        if (company.l10n_it_forfettario_tax_account_id != self.account_id
                and (not company.l10n_it_forfettario_tax_account_id
                     or self.env.user.has_group('account.group_account_manager'))):
            company.sudo().l10n_it_forfettario_tax_account_id = self.account_id
        return move
