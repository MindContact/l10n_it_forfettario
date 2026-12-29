# -*- coding: utf-8 -*-

from datetime import date

from odoo import models, fields, api

from .res_company import FORFETTARIO_THRESHOLD, FORFETTARIO_THRESHOLD_EXIT


class TaxSimulator(models.TransientModel):
    _name = 'l10n_it_forfettario.simulator'
    _description = 'Simulatore Fiscale Forfettario'

    company_id = fields.Many2one(
        'res.company', string="Azienda", default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    year = fields.Integer(
        string="Anno", required=True, default=lambda self: date.today().year)

    base_type = fields.Selection([
        ('cashed', 'Solo incassato'),
        ('forecast', 'Incassato + previsioni'),
    ], string="Punto di Partenza", default='forecast', required=True)

    extra_revenue = fields.Monetary(
        string="Incasso Aggiuntivo da Simulare", default=0.0,
        help="Quanto incasseresti in più entro il 31 dicembre dell'anno indicato.")

    target_net = fields.Monetary(
        string="Netto Desiderato nell'Anno", default=0.0,
        help="Quanto vuoi che ti resti in tasca dopo imposta e contributi.")
    required_revenue = fields.Monetary(
        string="Incasso Necessario", compute='_compute_target',
        help="Fatturato da incassare nell'anno per ottenere il netto desiderato.")
    required_extra = fields.Monetary(
        string="Ancora da Incassare", compute='_compute_target',
        help="Incasso necessario meno il fatturato di partenza.")
    required_over_threshold = fields.Boolean(compute='_compute_target')

    # Situazione di partenza
    base_revenue = fields.Monetary(string="Fatturato di Partenza", compute='_compute_simulation')
    base_taxes = fields.Monetary(string="Tasse di Partenza", compute='_compute_simulation')
    base_net = fields.Monetary(string="Netto di Partenza", compute='_compute_simulation')

    # Situazione simulata
    simulated_revenue = fields.Monetary(string="Fatturato Simulato", compute='_compute_simulation')
    simulated_taxable = fields.Monetary(string="Imponibile Simulato", compute='_compute_simulation')
    simulated_inps = fields.Monetary(string="INPS Simulata", compute='_compute_simulation')
    simulated_imposta = fields.Monetary(string="Imposta Simulata", compute='_compute_simulation')
    simulated_taxes = fields.Monetary(string="Tasse Simulate", compute='_compute_simulation')
    simulated_net = fields.Monetary(string="Netto Simulato", compute='_compute_simulation')

    # Differenze
    delta_taxes = fields.Monetary(string="Tasse in Più", compute='_compute_simulation')
    delta_net = fields.Monetary(string="Netto in Più", compute='_compute_simulation')
    effective_rate = fields.Float(
        string="Prelievo sull'Incasso Extra (%)", compute='_compute_simulation',
        help="Quanta parte dell'incasso aggiuntivo se ne va in tasse e contributi.")

    # Soglie
    threshold_left = fields.Monetary(
        string="Margine Residuo sugli 85.000 €", compute='_compute_simulation')
    threshold_state = fields.Selection([
        ('ok', 'Sotto soglia'),
        ('over', 'Oltre 85.000 €'),
        ('exit', 'Oltre 100.000 €'),
    ], string="Effetto sulla Soglia", compute='_compute_simulation')

    @api.depends('company_id', 'year', 'base_type', 'target_net')
    def _compute_target(self):
        for record in self:
            company = record.company_id
            target = record.target_net or 0.0
            if target <= 0:
                record.required_revenue = 0.0
                record.required_extra = 0.0
                record.required_over_threshold = False
                continue
            # Il netto cresce col fatturato: bisezione fino al centesimo
            low, high = 0.0, max(1000.0, target * 3)
            while company._l10n_it_forfettario_compute_taxes(high, year=record.year)['net'] < target:
                high *= 2
            for _step in range(60):
                middle = (low + high) / 2.0
                if company._l10n_it_forfettario_compute_taxes(middle, year=record.year)['net'] < target:
                    low = middle
                else:
                    high = middle
            forecast = company._l10n_it_forfettario_forecast_revenue(record.year)
            base = forecast['total'] if record.base_type == 'forecast' else forecast['cashed']
            record.required_revenue = round(high, 2)
            record.required_extra = max(0.0, round(high - base, 2))
            record.required_over_threshold = high >= FORFETTARIO_THRESHOLD

    @api.depends('company_id', 'year', 'base_type', 'extra_revenue')
    def _compute_simulation(self):
        for record in self:
            company = record.company_id
            forecast = company._l10n_it_forfettario_forecast_revenue(record.year)
            base_revenue = forecast['total'] if record.base_type == 'forecast' else forecast['cashed']

            base = company._l10n_it_forfettario_compute_taxes(
                base_revenue, year=record.year)
            simulated = company._l10n_it_forfettario_compute_taxes(
                base_revenue + (record.extra_revenue or 0.0), year=record.year)

            record.base_revenue = base['revenue']
            record.base_taxes = base['total_taxes']
            record.base_net = base['net']

            record.simulated_revenue = simulated['revenue']
            record.simulated_taxable = simulated['taxable']
            record.simulated_inps = simulated['inps']
            record.simulated_imposta = simulated['imposta']
            record.simulated_taxes = simulated['total_taxes']
            record.simulated_net = simulated['net']

            record.delta_taxes = round(simulated['total_taxes'] - base['total_taxes'], 2)
            record.delta_net = round(simulated['net'] - base['net'], 2)
            record.effective_rate = round(
                record.delta_taxes / record.extra_revenue * 100.0, 2) if record.extra_revenue else 0.0

            record.threshold_left = round(FORFETTARIO_THRESHOLD - simulated['revenue'], 2)
            if simulated['revenue'] >= FORFETTARIO_THRESHOLD_EXIT:
                record.threshold_state = 'exit'
            elif simulated['revenue'] >= FORFETTARIO_THRESHOLD:
                record.threshold_state = 'over'
            else:
                record.threshold_state = 'ok'
