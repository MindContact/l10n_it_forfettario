# -*- coding: utf-8 -*-

from odoo import models, fields, tools

from .res_company import FORFETTARIO_THRESHOLD


class CashFlow(models.Model):
    """Vista SQL in sola lettura che unifica entrate e uscite dell'anno.

    Esiste per alimentare grafici e pivot: mettere insieme fatture, lavori
    previsti e scadenze in Python significherebbe ricalcolare tutto a ogni
    apertura. Non contiene logica fiscale — quella resta su ``res.company``.
    """
    _name = 'l10n_it_forfettario.cash.flow'
    _description = 'Andamento Entrate e Uscite Forfettario'
    _auto = False
    _order = 'date asc'
    _rec_name = 'name'

    name = fields.Char(string="Descrizione", readonly=True)
    company_id = fields.Many2one('res.company', string="Azienda", readonly=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', string="Controparte", readonly=True)
    date = fields.Date(string="Data", readonly=True)
    year = fields.Integer(string="Anno", readonly=True)
    flow_type = fields.Selection([
        ('invoice', 'Fatturato Emesso'),
        ('expected', 'Lavoro da Fatturare (ponderato)'),
        ('tax', 'Scadenza Fiscale'),
        ('bill', 'Fattura Fornitore da Pagare'),
    ], string="Tipo di Flusso", readonly=True)
    amount = fields.Monetary(
        string="Importo", readonly=True,
        help="Positivo per le entrate, negativo per le uscite.")
    amount_cumulative = fields.Monetary(
        string="Fatturato Cumulato", readonly=True,
        help="Somma progressiva del fatturato emesso dall'inizio dell'anno. "
             "Valorizzata solo sulle righe di fatturato: serve a vedere quanto "
             "manca alla soglia degli 85.000 €.")
    threshold_left = fields.Monetary(
        string="Margine sugli 85.000 €", readonly=True,
        help="Quanto resta prima della soglia di permanenza nel regime.")

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                WITH bollo AS (
                    SELECT res_id FROM ir_model_data
                     WHERE module = 'l10n_it_forfettario'
                       AND name = 'product_product_marca_da_bollo'
                )
                SELECT ROW_NUMBER() OVER (ORDER BY t.date, t.flow_type) AS id,
                       t.*,
                       -- Progressivo del solo fatturato emesso: è la grandezza
                       -- che si confronta con la soglia di permanenza
                       CASE WHEN t.flow_type = 'invoice' THEN
                            SUM(t.amount) FILTER (WHERE t.flow_type = 'invoice')
                                OVER (PARTITION BY t.company_id, t.year
                                      ORDER BY t.date, t.flow_type
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                       END AS amount_cumulative,
                       CASE WHEN t.flow_type = 'invoice' THEN
                            %s - SUM(t.amount) FILTER (WHERE t.flow_type = 'invoice')
                                OVER (PARTITION BY t.company_id, t.year
                                      ORDER BY t.date, t.flow_type
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                       END AS threshold_left
                  FROM (
                    -- Fatturato emesso, marca da bollo esclusa
                    SELECT am.company_id,
                           am.invoice_date AS date,
                           EXTRACT(YEAR FROM am.invoice_date)::int AS year,
                           'invoice'::varchar AS flow_type,
                           am.name AS name,
                           am.partner_id,
                           SUM(CASE WHEN am.move_type = 'out_refund'
                                    THEN -aml.price_subtotal ELSE aml.price_subtotal END) AS amount
                      FROM account_move am
                      JOIN account_move_line aml ON aml.move_id = am.id
                     WHERE am.move_type IN ('out_invoice', 'out_refund')
                       AND am.state = 'posted'
                       AND am.invoice_date IS NOT NULL
                       AND aml.display_type = 'product'
                       AND (aml.product_id IS NULL OR aml.product_id NOT IN (SELECT res_id FROM bollo))
                     GROUP BY am.id, am.company_id, am.invoice_date, am.name,
                              am.partner_id, am.move_type

                    UNION ALL

                    -- Lavori non ancora fatturati, ponderati per probabilità
                    SELECT er.company_id,
                           er.date_expected_payment,
                           EXTRACT(YEAR FROM er.date_expected_payment)::int,
                           'expected'::varchar,
                           er.name,
                           er.partner_id,
                           er.amount_weighted
                      FROM l10n_it_forfettario_expected_revenue er
                     WHERE er.state IN ('draft', 'confirmed')
                       AND er.date_expected_payment IS NOT NULL

                    UNION ALL

                    -- Scadenze fiscali ancora aperte o pagate, come uscita
                    SELECT td.company_id,
                           td.date_due,
                           EXTRACT(YEAR FROM td.date_due)::int,
                           'tax'::varchar,
                           td.name,
                           NULL::integer,
                           -td.amount
                      FROM l10n_it_forfettario_tax_deadline td
                     WHERE td.state <> 'cancelled'
                       AND td.date_due IS NOT NULL

                    UNION ALL

                    -- Fatture fornitore ancora da pagare
                    SELECT am.company_id,
                           am.invoice_date,
                           EXTRACT(YEAR FROM am.invoice_date)::int,
                           'bill'::varchar,
                           am.name,
                           am.partner_id,
                           -(CASE WHEN am.move_type = 'in_refund' THEN -1 ELSE 1 END)
                             * ABS(am.amount_residual)
                      FROM account_move am
                     WHERE am.move_type IN ('in_invoice', 'in_refund')
                       AND am.state = 'posted'
                       AND am.payment_state IN ('not_paid', 'partial')
                       AND am.invoice_date IS NOT NULL
                  ) t
            )
        """ % (self._table, FORFETTARIO_THRESHOLD))
