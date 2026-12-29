# -*- coding: utf-8 -*-

from odoo import models, fields, api

from .ravvedimento import LEGAL_INTEREST


class LegalInterest(models.Model):
    """Tasso di interesse legale di un anno (art. 1284 c.c.).

    Lo fissa un decreto del MEF ogni dicembre per l'anno dopo: sta in tabella
    perché si possa aggiornare senza attendere una nuova versione del modulo.
    """
    _name = 'l10n_it_forfettario.legal.interest'
    _description = 'Tasso di Interesse Legale per Anno'
    _order = 'year desc'
    _rec_name = 'year'

    year = fields.Integer(string="Anno", required=True)
    rate = fields.Float(string="Tasso Legale (%)", required=True, digits=(16, 3))

    _sql_constraints = [
        ('year_uniq', 'unique(year)', "Esiste già un tasso legale per questo anno."),
    ]

    @api.model
    def _rates(self):
        """Tabella anno → tasso: le righe registrate prevalgono sui valori di partenza."""
        rates = dict(LEGAL_INTEREST)
        rates.update({row.year: row.rate for row in self.sudo().search([])})
        return rates
