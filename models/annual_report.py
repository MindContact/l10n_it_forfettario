# -*- coding: utf-8 -*-

import base64
import csv
import io
import re
import zipfile
from datetime import date

from odoo import models, fields, _


class AnnualReport(models.TransientModel):
    """Wizard di stampa del quadro fiscale annuale.

    Raccoglie i dati e li passa al template QWeb: nessun calcolo proprio, tutto
    arriva dagli helper di ``res.company``.
    """
    _name = 'l10n_it_forfettario.annual.report'
    _description = 'Quadro Fiscale Annuale'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    year = fields.Integer(
        string="Anno d'Imposta", required=True,
        default=lambda self: date.today().year - 1,
        help="Di norma si stampa a gennaio per l'anno appena chiuso.")

    def action_print(self):
        self.ensure_one()
        return self.env.ref(
            'l10n_it_forfettario.action_report_forfettario_annual').report_action(
                self, config=False)

    def _get_report_data(self):
        """Dati del quadro annuale, pronti per il template."""
        self.ensure_one()
        company = self.company_id
        year = self.year
        Deadline = self.env['l10n_it_forfettario.tax.deadline']

        revenue = company._l10n_it_forfettario_cashed_revenue(year)
        deduction = company._l10n_it_forfettario_deduction_amount(year)
        taxes = company._l10n_it_forfettario_compute_taxes(
            revenue, inps_deductible=deduction, year=year)

        # Fatture che hanno concorso al reddito dell'anno, con quanto incassato
        if company.l10n_it_forfettario_cash_basis == 'payment':
            cashed = company._l10n_it_forfettario_cashed_amounts(year)
            invoices = [{
                'move': move,
                'cashed': round(amount, 2),
            } for move, amount in sorted(cashed.items(), key=lambda i: i[0].invoice_date or date.min)]
        else:
            moves = self.env['account.move'].search([
                ('company_id', '=', company.id),
                ('move_type', 'in', ('out_invoice', 'out_refund')),
                ('state', '=', 'posted'),
                ('payment_state', 'in', ('paid', 'in_payment', 'reversed')),
            ] + company._l10n_it_forfettario_year_domain(year))
            invoices = [{'move': move, 'cashed': abs(move.amount_total_signed)}
                        for move in moves.sorted('invoice_date')]

        competence = Deadline.search([
            ('company_id', '=', company.id),
            ('year', '=', year),
            ('state', '!=', 'cancelled'),
        ])
        payments = Deadline.search([
            ('company_id', '=', company.id),
            ('state', '=', 'paid'),
            ('payment_date', '>=', date(year, 1, 1)),
            ('payment_date', '<=', date(year, 12, 31)),
        ], order='payment_date, date_due, id')

        return {
            'company': company,
            'year': year,
            'taxes': taxes,
            'invoices': invoices,
            'invoice_count': len(invoices),
            'competence_deadlines': competence,
            'competence_total': round(sum(competence.mapped('amount')), 2),
            'competence_paid': round(sum(competence.mapped('amount_paid')), 2),
            'competence_residual': round(sum(
                competence.filtered(lambda d: d.state != 'paid').mapped('amount_residual')), 2),
            'declaration': self._get_declaration_data(revenue),
            'payments': payments,
            'payments_total': round(sum(payments.mapped('amount_paid')), 2),
            'inps_paid': company._l10n_it_forfettario_inps_paid(year),
            'rc_vat': company._l10n_it_forfettario_reverse_charge_vat(year),
            'cash_basis_label': dict(
                company._fields['l10n_it_forfettario_cash_basis'].selection
            ).get(company.l10n_it_forfettario_cash_basis, ''),
            'deduction_label': dict(
                company._fields['l10n_it_forfettario_deduction_basis'].selection
            ).get(company.l10n_it_forfettario_deduction_basis, ''),
        }

    def _get_declaration_data(self, revenue):
        """Numeri del quadro LM (e RR per artigiani e commercianti).

        La dichiarazione deduce i contributi **versati** nell'anno, qualunque sia
        il criterio scelto per l'accantonamento: qui si usa sempre quello.
        """
        self.ensure_one()
        company = self.company_id
        year = self.year
        Deadline = self.env['l10n_it_forfettario.tax.deadline']
        inps_paid = company._l10n_it_forfettario_inps_paid(year)
        taxes = company._l10n_it_forfettario_compute_taxes(
            revenue, inps_deductible=inps_paid, year=year)
        deducted = min(inps_paid, taxes['taxable'])
        acconti = Deadline._acconti_versati(
            company, year, ('imposta_acconto_1', 'imposta_acconto_2'))
        difference = round(taxes['imposta'] - acconti, 2)
        data = {
            'revenue': taxes['revenue'],
            'coefficient': company.l10n_it_forfettario_ateco_coef or 67.0,
            'gross_income': taxes['taxable'],
            'contributions': round(deducted, 2),
            'net_income': taxes['taxable_for_imposta'],
            'imposta': taxes['imposta'],
            'advances': round(acconti, 2),
            'debit': max(0.0, difference),
            'credit': max(0.0, -difference),
            'rr': False,
        }
        if company.l10n_it_forfettario_inps_type == 'commercianti':
            params = company._l10n_it_forfettario_inps_params(year)
            due = company._l10n_it_forfettario_compute_taxes(revenue, year=year)
            inps_acconti = Deadline._acconti_versati(
                company, year, ('inps_acconto_1', 'inps_acconto_2'))
            minimale = params['minimale'] or 0.0
            data['rr'] = {
                'income': taxes['taxable'],
                'minimale': minimale,
                'excess': max(0.0, round(taxes['taxable'] - minimale, 2)),
                'fixed': due['inps_fixed'],
                'variable': due['inps_variable'],
                'advances': round(inps_acconti, 2),
                'balance': round(due['inps_variable'] - inps_acconti, 2),
            }
        return data

    # ------------------------------------------------------------------
    # Pacchetto per il commercialista
    # ------------------------------------------------------------------

    def _package_csv(self, header, rows):
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=';')
        writer.writerow(header)
        # A text cell starting with one of these is run as a formula by spreadsheets;
        # supplier names and bill numbers come from documents written by others.
        writer.writerows(
            ["'" + cell if isinstance(cell, str) and cell[:1] in ('=', '+', '-', '@', '\t', '\r')
             else cell for cell in row]
            for row in rows)
        # BOM: senza, Excel legge gli accenti come simboli
        return buffer.getvalue().encode('utf-8-sig')

    def _package_files(self):
        """Contenuto dello zip: {percorso: bytes}."""
        self.ensure_one()
        company = self.company_id
        year = self.year
        data = self._get_report_data()
        Move = self.env['account.move']
        files = {}

        pdf = self.env['ir.actions.report']._render_qweb_pdf(
            'l10n_it_forfettario.action_report_forfettario_annual', self.ids)[0]
        files['Quadro Fiscale %s.pdf' % year] = pdf

        issued = Move.search([
            ('company_id', '=', company.id),
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('state', '=', 'posted'),
        ] + company._l10n_it_forfettario_year_domain(year), order='invoice_date, name')
        # una fattura di un anno prima incassata quest'anno fa reddito: va allegata
        cashed = Move.browse([row['move'].id for row in data['invoices']])
        bills = Move.search([
            ('company_id', '=', company.id),
            ('move_type', 'in', ('in_invoice', 'in_refund')),
            ('state', '=', 'posted'),
        ] + company._l10n_it_forfettario_year_domain(year), order='invoice_date, name')

        def add_attachments(records, folder):
            attachments = self.env['ir.attachment'].search([
                ('res_model', '=', records._name),
                ('res_id', 'in', records.ids),
                ('type', '=', 'binary'),
            ])
            names = dict(records.mapped(
                lambda m: (m.id, m.name or getattr(m, 'ref', False) or str(m.id))))
            for attachment in attachments:
                if not attachment.datas:
                    continue
                prefix = re.sub(r'[^A-Za-z0-9._-]+', '_', names[attachment.res_id])
                name = re.sub(r'[\\/]+', '_', attachment.name or 'allegato')
                path = '%s/%s - %s' % (folder, prefix, name)
                while path in files:
                    path = path.replace(' - ', ' - bis ', 1)
                files[path] = base64.b64decode(attachment.datas)

        add_attachments(issued | cashed, 'Fatture emesse')
        add_attachments(bills, 'Fatture fornitori')
        # Deleghe e quietanze: gli F24 archiviati nell'anno e i file allegati
        # direttamente alle scadenze versate
        f24s = self.env['l10n_it_forfettario.f24'].search([
            ('company_id', '=', company.id),
            ('payment_date', '>=', date(year, 1, 1)),
            ('payment_date', '<=', date(year, 12, 31)),
        ]) | data['payments'].mapped('f24_id')
        add_attachments(f24s, 'F24')
        add_attachments(data['payments'], 'F24')

        cashed_by_move = {row['move'].id: row['cashed'] for row in data['invoices']}
        files['fatture_emesse.csv'] = self._package_csv(
            ['Data', 'Numero', 'Cliente', 'Compenso', "Incassato nell'anno", 'Stato pagamento'],
            [[move.invoice_date, move.name, move.partner_id.name,
              move.l10n_it_forfettario_taxable_revenue,
              cashed_by_move.get(move.id, 0.0), move.payment_state]
             for move in (issued | cashed).sorted(lambda m: (m.invoice_date, m.name))])
        files['fatture_fornitori.csv'] = self._package_csv(
            ['Data', 'Numero', 'Fornitore', 'Imponibile', 'Totale', 'Stato pagamento'],
            [[move.invoice_date, move.ref or move.name, move.partner_id.name,
              move.amount_untaxed, move.amount_total, move.payment_state]
             for move in bills])
        files['versamenti.csv'] = self._package_csv(
            ['Data versamento', 'Descrizione', 'Tipo', 'Anno di competenza',
             'Riferimento F24', 'F24', 'Importo'],
            [[deadline.payment_date, deadline.name, deadline.tax_type, deadline.year,
              deadline.payment_ref or '', deadline.f24_id.name or '', deadline.amount_paid]
             for deadline in data['payments']])
        return files

    def action_download_package(self):
        """Scarica lo zip con tutto ciò che serve allo studio per l'anno."""
        self.ensure_one()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path, content in sorted(self._package_files().items()):
                archive.writestr(path, content)
        attachment = self.env['ir.attachment'].create({
            'name': _("Documentazione commercialista %s.zip") % self.year,
            'type': 'binary',
            'datas': base64.b64encode(buffer.getvalue()),
            'mimetype': 'application/zip',
            # legato al wizard: sparisce con lui, senza accumulare archivi
            'res_model': self._name,
            'res_id': self.id,
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def _report_title(self):
        self.ensure_one()
        return _("Quadro Fiscale %s") % self.year
