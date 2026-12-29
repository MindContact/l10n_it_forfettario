# -*- coding: utf-8 -*-

from odoo import models, fields


class InpsYear(models.Model):
    """Parametri INPS di un singolo anno.

    Aliquota, quota fissa e minimale cambiano a ogni circolare INPS. Senza una
    riga per l'anno valgono i valori delle impostazioni: così chi non compila
    nulla continua a lavorare come prima, e chi rigenera un anno passato lo fa
    con i numeri di quell'anno.
    """
    _name = 'l10n_it_forfettario.inps.year'
    _description = 'Parametri INPS per Anno'
    _order = 'year desc'
    _rec_name = 'year'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    year = fields.Integer(string="Anno", required=True)
    inps_rate = fields.Float(
        string="Aliquota INPS (%)", required=True,
        default=lambda self: self.env.company.l10n_it_forfettario_inps_rate)
    inps_fixed = fields.Float(
        string="Quota Fissa INPS (€)",
        default=lambda self: self.env.company.l10n_it_forfettario_inps_fixed,
        help="Quota fissa annua prima della riduzione del 35%, come nelle impostazioni.")
    inps_minimale = fields.Float(
        string="Minimale INPS (€)",
        default=lambda self: self.env.company.l10n_it_forfettario_inps_minimale)

    _sql_constraints = [
        ('company_year_uniq', 'unique(company_id, year)',
         "Esiste già una riga di parametri INPS per questo anno."),
    ]
