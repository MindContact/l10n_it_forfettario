# -*- coding: utf-8 -*-

import base64
import csv
import io
import re
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from itertools import islice

from markupsafe import Markup

from odoo import models, fields, _
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang, format_date

# Intestazioni riconosciute, già normalizzate (minuscole, senza accenti).
# L'ordine conta: vince la prima che compare nel file.
HEADER_DATE = ('data contabile', 'data operazione', 'data registrazione',
               'data movimento', 'data', 'date')
HEADER_LABEL = ('descrizione', 'causale', 'descrizione operazione', 'operazione',
                'dettagli', 'description')
HEADER_LABEL_EXTRA = ('descrizione estesa', 'descrizione completa', 'dettaglio', 'note')
HEADER_AMOUNT = ('importo', 'amount')
HEADER_CREDIT = ('accrediti', 'accredito', 'avere', 'entrate')
HEADER_DEBIT = ('addebiti', 'addebito', 'dare', 'uscite')
DATE_FORMATS = ('%d/%m/%Y', '%d.%m.%Y', '%d-%m-%Y', '%Y-%m-%d', '%d/%m/%y', '%d.%m.%y')
# Un movimento scritto a mano (giroconto, F24) compare in banca entro pochi giorni
MANUAL_MATCH_DAYS = 5
HEADER_SCAN_ROWS = 60
# A year of bank movements is a few hundred KB: beyond these sizes the file is
# not a statement, and reading it would only exhaust the server memory
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 50 * 1024 * 1024
MAX_ROWS = 20000


def _norm(value):
    text = unicodedata.normalize('NFKD', str(value or ''))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', text).strip().lower()


def parse_amount(value):
    """Numero da cella o da testo in formato italiano o inglese."""
    if value is None or value == '':
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r'[^\d,.\-+]', '', str(value))
    if not text or text in '+-':
        return 0.0
    if ',' in text and '.' in text:
        # l'ultimo separatore è quello decimale
        if text.rfind(',') > text.rfind('.'):
            text = text.replace('.', '').replace(',', '.')
        else:
            text = text.replace(',', '')
    elif ',' in text:
        text = text.replace(',', '.')
    try:
        return float(text)
    except ValueError:
        return 0.0


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or '').strip()[:10]
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


class StatementImport(models.TransientModel):
    """Importa i movimenti di un estratto conto esportato dalla banca.

    Serve ad avere in Odoo il saldo vero dei conti senza digitare: i movimenti
    entrano nel registro di banca, quelli già presenti si saltano. Non
    riconcilia le fatture: per quello restano gli strumenti di Odoo.
    """
    _name = 'l10n_it_forfettario.statement.import'
    _description = 'Importazione Movimenti Bancari'

    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    journal_id = fields.Many2one(
        'account.journal', string="Conto", required=True,
        domain="[('type', '=', 'bank'), ('company_id', '=', company_id)]",
        default=lambda self: self.env['account.journal'].search([
            ('type', '=', 'bank'), ('company_id', '=', self.env.company.id),
            ('id', '!=', self.env.company.l10n_it_forfettario_salvadanaio_journal_id.id),
        ], limit=1))
    data_file = fields.Binary(string="File della Banca", required=True)
    filename = fields.Char()
    state = fields.Selection(
        [('upload', 'File'), ('preview', 'Controllo'), ('done', 'Fatto')],
        default='upload', required=True)
    summary = fields.Html(readonly=True, sanitize=False)

    # ------------------------------------------------------------------
    # Lettura del file
    # ------------------------------------------------------------------

    def _read_rows(self):
        """Righe grezze del file: liste di celle."""
        self.ensure_one()
        content = base64.b64decode(self.data_file or b'')
        if len(content) > MAX_FILE_BYTES:
            raise UserError(_("Il file è troppo grande: il limite è 5 MB."))
        rows = self._read_rows_from(content)
        if len(rows) > MAX_ROWS:
            raise UserError(_(
                "Il file ha troppe righe: il limite è %s. Esporta un periodo più breve."
            ) % MAX_ROWS)
        return rows

    def _read_rows_from(self, content):
        name = (self.filename or '').lower()
        if name.endswith(('.xlsx', '.xlsm')) or content[:2] == b'PK':
            try:
                # xlsx is a zip: a tiny file can unpack to gigabytes
                with zipfile.ZipFile(io.BytesIO(content)) as archive:
                    unpacked = sum(info.file_size for info in archive.infolist())
            except zipfile.BadZipFile as error:
                raise UserError(_("Il file Excel non si legge: %s") % error)
            if unpacked > MAX_UNPACKED_BYTES:
                raise UserError(_("Il file è troppo grande: il limite è 5 MB."))
            try:
                import openpyxl
                book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                return [list(row) for row in islice(
                    book.worksheets[0].iter_rows(values_only=True), MAX_ROWS + 1)]
            except Exception as error:
                raise UserError(_("Il file Excel non si legge: %s") % error)
        if name.endswith('.xls'):
            try:
                import xlrd
                sheet = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
                rows = []
                for index in range(sheet.nrows):
                    row = []
                    for cell in sheet.row(index):
                        if cell.ctype == xlrd.XL_CELL_DATE:
                            row.append(xlrd.xldate_as_datetime(cell.value, sheet.book.datemode))
                        else:
                            row.append(cell.value)
                    rows.append(row)
                return rows
            except Exception as error:
                raise UserError(_("Il file Excel non si legge: %s") % error)
        try:
            text = content.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = content.decode('latin-1')
        sample = text[:4096]
        delimiter = max(';,\t', key=sample.count)
        return [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]

    def _parse(self):
        """Movimenti del file: lista di ``(data, importo, descrizione)``."""
        rows = self._read_rows()
        columns = None
        start = 0
        for index, row in enumerate(rows[:HEADER_SCAN_ROWS]):
            names = [_norm(cell) for cell in row]

            def find(candidates):
                for candidate in candidates:
                    if candidate in names:
                        return names.index(candidate)
                return None

            found = {
                'date': find(HEADER_DATE), 'label': find(HEADER_LABEL),
                'extra': find(HEADER_LABEL_EXTRA), 'amount': find(HEADER_AMOUNT),
                'credit': find(HEADER_CREDIT), 'debit': find(HEADER_DEBIT),
            }
            has_amount = found['amount'] is not None or (
                found['credit'] is not None or found['debit'] is not None)
            if found['date'] is not None and has_amount:
                columns, start = found, index + 1
                break
        if not columns:
            raise UserError(_(
                "Non trovo la riga delle intestazioni. Servono una colonna con la data "
                "(es. «Data contabile») e l'importo («Importo», oppure «Accrediti» e "
                "«Addebiti», «Dare» e «Avere», «Entrate» e «Uscite»)."))

        def cell(row, key):
            position = columns[key]
            return row[position] if position is not None and position < len(row) else None

        lines = []
        for row in rows[start:]:
            day = parse_date(cell(row, 'date'))
            if not day:
                continue
            if columns['amount'] is not None:
                amount = parse_amount(cell(row, 'amount'))
            else:
                amount = abs(parse_amount(cell(row, 'credit'))) - abs(parse_amount(cell(row, 'debit')))
            amount = round(amount, 2)
            if not amount:
                continue
            label = ' - '.join(filter(None, [
                str(cell(row, 'label') or '').strip(), str(cell(row, 'extra') or '').strip()]))
            lines.append((day, amount, re.sub(r'\s+', ' ', label) or _("Movimento bancario")))
        if not lines:
            raise UserError(_("Nel file non ci sono movimenti con data e importo."))
        return lines

    def _split_new(self, lines):
        """Separa i movimenti nuovi da quelli già in contabilità.

        Un movimento è già presente se lo stesso estratto è stato importato
        (stessa data, importo e descrizione) o se una registrazione scritta a
        mano sullo stesso conto ha lo stesso importo a pochi giorni di distanza:
        giroconti verso il salvadanaio e F24 registrati dallo scadenziario.
        Ogni riga in contabilità ne assorbe una sola del file.
        """
        self.ensure_one()
        account = self.journal_id.default_account_id
        if not account:
            raise UserError(_("Il registro scelto non ha un conto predefinito."))
        days = [line[0] for line in lines]
        existing = self.env['account.move.line'].search([
            ('company_id', '=', self.company_id.id),
            ('account_id', '=', account.id),
            ('parent_state', '=', 'posted'),
            ('date', '>=', min(days) - timedelta(days=MANUAL_MATCH_DAYS)),
            ('date', '<=', max(days) + timedelta(days=MANUAL_MATCH_DAYS)),
        ])
        imported = [[l.date, round(l.balance, 2), l.statement_line_id.payment_ref or '']
                    for l in existing if l.statement_line_id]
        manual = [[l.date, round(l.balance, 2)] for l in existing if not l.statement_line_id]
        new, known = [], []
        for day, amount, label in lines:
            same = next((e for e in imported if e == [day, amount, label]), None)
            if same:
                imported.remove(same)
                known.append((day, amount, label))
                continue
            close = sorted(
                (e for e in manual
                 if e[1] == amount and abs((e[0] - day).days) <= MANUAL_MATCH_DAYS),
                key=lambda e: abs((e[0] - day).days))
            if close:
                manual.remove(close[0])
                known.append((day, amount, label))
                continue
            new.append((day, amount, label))
        return new, known

    # ------------------------------------------------------------------
    # Azioni
    # ------------------------------------------------------------------

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _("Importa Movimenti Bancari"),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _summary(self, new, known, done=False):
        currency = self.company_id.currency_id

        def money(amount):
            return formatLang(self.env, amount, currency_obj=currency)

        inflow = sum(a for _d, a, _l in new if a > 0)
        outflow = sum(a for _d, a, _l in new if a < 0)
        html = Markup('<ul class="mb-2"><li>%s</li><li>%s</li><li>%s</li></ul>') % (
            (_("%s movimenti importati") if done else _("%s movimenti nuovi da importare"))
            % len(new),
            _("%s già presenti in contabilità, saltati") % len(known),
            _("Entrate %(inflow)s, uscite %(outflow)s") % {
                'inflow': money(inflow), 'outflow': money(outflow)},
        )
        if new and not done:
            html += Markup(
                '<table class="table table-sm mb-0"><thead><tr><th>%s</th><th>%s</th>'
                '<th class="text-end">%s</th></tr></thead><tbody>'
            ) % (_("Data"), _("Descrizione"), _("Importo"))
            for day, amount, label in new[:15]:
                html += Markup('<tr><td>%s</td><td>%s</td><td class="text-end">%s</td></tr>') % (
                    format_date(self.env, day), label[:90], money(amount))
            html += Markup('</tbody></table>')
            if len(new) > 15:
                html += Markup('<p class="text-muted mt-1">%s</p>') % (
                    _("… e altri %s movimenti.") % (len(new) - 15))
        return html

    def action_preview(self):
        """Legge il file e mostra cosa verrebbe importato, senza scrivere nulla."""
        self.ensure_one()
        new, known = self._split_new(self._parse())
        self.write({'state': 'preview', 'summary': self._summary(new, known)})
        return self._reopen()

    def action_import(self):
        self.ensure_one()
        new, known = self._split_new(self._parse())
        self.env['account.bank.statement.line'].create([{
            'journal_id': self.journal_id.id,
            'date': day,
            'payment_ref': label,
            'amount': amount,
        } for day, amount, label in new])
        self.write({'state': 'done', 'summary': self._summary(new, known, done=True)})
        return self._reopen()

    def action_back(self):
        self.ensure_one()
        self.write({'state': 'upload', 'summary': False})
        return self._reopen()
