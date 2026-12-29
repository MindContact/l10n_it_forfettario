# -*- coding: utf-8 -*-

from datetime import date

from odoo import models, fields, api, _

from .res_company import LIMITE_REDDITI_DIPENDENTE, LIMITE_SPESE_PERSONALE


class RegimeRequirements(models.Model):
    _name = 'l10n_it_forfettario.requirements'
    _description = 'Requisiti di Permanenza nel Regime Forfettario'
    _order = 'year desc, id desc'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    year = fields.Integer(
        string="Anno", required=True, index=True,
        default=lambda self: date.today().year)

    employee_income = fields.Monetary(
        string="Redditi da Lavoro Dipendente o Pensione",
        help="Redditi percepiti nell'anno oltre all'attività autonoma. Oltre 30.000 € "
             "si esce dal regime forfettario dall'anno successivo.")
    employee_income_ceased = fields.Boolean(
        string="Rapporto di Lavoro Cessato",
        help="Se il rapporto di lavoro dipendente è cessato nel corso dell'anno, "
             "il limite dei 30.000 € non si applica.")
    staff_costs = fields.Monetary(
        string="Spese per Personale e Collaboratori",
        help="Spese lorde per lavoro dipendente, collaboratori e compensi a soci. "
             "Oltre 20.000 € si esce dal regime forfettario dall'anno successivo.")
    note = fields.Text(string="Note")

    employee_income_alert = fields.Boolean(compute='_compute_alerts', string="Limite Redditi Superato")
    staff_costs_alert = fields.Boolean(compute='_compute_alerts', string="Limite Spese Superato")
    has_alert = fields.Boolean(compute='_compute_alerts', string="Requisiti a Rischio")

    _sql_constraints = [
        ('company_year_uniq', 'unique(company_id, year)',
         "Esiste già una scheda requisiti per questa azienda e questo anno."),
    ]

    @api.depends('employee_income', 'employee_income_ceased', 'staff_costs')
    def _compute_alerts(self):
        for record in self:
            record.employee_income_alert = (
                not record.employee_income_ceased
                and record.employee_income > LIMITE_REDDITI_DIPENDENTE
            )
            record.staff_costs_alert = record.staff_costs > LIMITE_SPESE_PERSONALE
            record.has_alert = record.employee_income_alert or record.staff_costs_alert

    @api.depends('year', 'company_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = _("Requisiti Regime %s") % record.year

    @api.model
    def _get_for_year(self, company, year):
        """Scheda requisiti dell'anno, se esiste (recordset vuoto altrimenti)."""
        return self.search([
            ('company_id', '=', company.id),
            ('year', '=', year),
        ], limit=1)
