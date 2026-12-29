# -*- coding: utf-8 -*-

from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    l10n_it_is_forfettario = fields.Boolean(
        related='company_id.l10n_it_is_forfettario', 
        readonly=False
    )
    
    l10n_it_forfettario_ateco_coef = fields.Float(
        related='company_id.l10n_it_forfettario_ateco_coef', 
        readonly=False
    )
    
    l10n_it_forfettario_imposta_rate = fields.Selection(
        related='company_id.l10n_it_forfettario_imposta_rate', 
        readonly=False
    )
    
    l10n_it_forfettario_inps_type = fields.Selection(
        related='company_id.l10n_it_forfettario_inps_type', 
        readonly=False
    )
    
    l10n_it_forfettario_inps_rate = fields.Float(
        related='company_id.l10n_it_forfettario_inps_rate', 
        readonly=False
    )
    
    l10n_it_forfettario_inps_fixed = fields.Float(
        related='company_id.l10n_it_forfettario_inps_fixed', 
        readonly=False
    )
    
    l10n_it_forfettario_inps_reduction_date = fields.Date(
        related='company_id.l10n_it_forfettario_inps_reduction_date',
        readonly=False
    )

    l10n_it_forfettario_inps_reduction = fields.Boolean(
        related='company_id.l10n_it_forfettario_inps_reduction', 
        readonly=False
    )
    
    l10n_it_forfettario_rivalsa_inps = fields.Boolean(
        related='company_id.l10n_it_forfettario_rivalsa_inps',
        readonly=False
    )

    l10n_it_forfettario_bollo_charge = fields.Boolean(
        related='company_id.l10n_it_forfettario_bollo_charge',
        readonly=False
    )

    l10n_it_forfettario_inps_minimale = fields.Float(
        related='company_id.l10n_it_forfettario_inps_minimale',
        readonly=False
    )

    l10n_it_forfettario_diritto_camerale = fields.Float(
        related='company_id.l10n_it_forfettario_diritto_camerale',
        readonly=False
    )

    l10n_it_forfettario_data_inizio_attivita = fields.Date(
        related='company_id.l10n_it_forfettario_data_inizio_attivita',
        readonly=False
    )

    l10n_it_forfettario_reminder_days_first = fields.Integer(
        related='company_id.l10n_it_forfettario_reminder_days_first',
        readonly=False
    )

    l10n_it_forfettario_reminder_days_second = fields.Integer(
        related='company_id.l10n_it_forfettario_reminder_days_second',
        readonly=False
    )

    l10n_it_forfettario_reverse_charge = fields.Boolean(
        related='company_id.l10n_it_forfettario_reverse_charge',
        readonly=False
    )

    l10n_it_forfettario_rc_vat_rate = fields.Float(
        related='company_id.l10n_it_forfettario_rc_vat_rate',
        readonly=False
    )

    l10n_it_forfettario_cash_basis = fields.Selection(
        related='company_id.l10n_it_forfettario_cash_basis',
        readonly=False
    )

    l10n_it_forfettario_deduction_basis = fields.Selection(
        related='company_id.l10n_it_forfettario_deduction_basis',
        readonly=False
    )

    l10n_it_forfettario_acconto_split = fields.Selection(
        related='company_id.l10n_it_forfettario_acconto_split',
        readonly=False
    )

    l10n_it_forfettario_salvadanaio_journal_id = fields.Many2one(
        related='company_id.l10n_it_forfettario_salvadanaio_journal_id',
        readonly=False
    )

    l10n_it_forfettario_tax_account_id = fields.Many2one(
        related='company_id.l10n_it_forfettario_tax_account_id',
        readonly=False
    )

    l10n_it_forfettario_set_aside_reminder = fields.Boolean(
        related='company_id.l10n_it_forfettario_set_aside_reminder',
        readonly=False
    )
