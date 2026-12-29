# -*- coding: utf-8 -*-

import re

from markupsafe import Markup, escape

from odoo import models, fields, api, _
from odoo.tools import file_open


def changelog_to_html(text):
    """Rende il CHANGELOG (Markdown essenziale) per la pagina delle novità.

    Bastano titoli, elenchi, grassetto, corsivo e codice: il file segue
    Keep a Changelog e non usa altro. Le sezioni vuote non si mostrano.
    """
    def inline(raw):
        out = str(escape(raw))
        out = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'\1', out)
        out = re.sub(r'`([^`]+)`', r'<code>\1</code>', out)
        out = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', out)
        out = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', out)
        return out

    sections, current = [], None
    for line in text.splitlines():
        line = line.rstrip()
        if line.startswith('## '):
            current = {'title': line[3:].strip(), 'body': []}
            sections.append(current)
        elif current is not None and line:
            current['body'].append(line)

    html = []
    for section in sections:
        if not section['body']:
            continue
        html.append('<h3 class="mt-4">%s</h3>' % inline(
            section['title'].replace('[', '').replace(']', '')))
        in_list = False
        for line in section['body']:
            if line.startswith(('- ', '* ')):
                if not in_list:
                    html.append('<ul>')
                    in_list = True
                html.append('<li>%s</li>' % inline(line[2:]))
                continue
            if in_list:
                html.append('</ul>')
                in_list = False
            if line.startswith('### '):
                html.append('<h5 class="mt-3 text-muted">%s</h5>' % inline(line[4:]))
            else:
                html.append('<p>%s</p>' % inline(line))
        if in_list:
            html.append('</ul>')
    return Markup(''.join(html))


class ForfettarioGuide(models.TransientModel):
    """Guida integrata del modulo.

    Il testo vive nella vista. Il modello serve solo ad adattarlo alla
    configurazione dell'azienda (bollo, rivalsa, reverse charge, salvadanaio)
    e ad aprire le schermate di cui parla.
    """
    _name = 'l10n_it_forfettario.guide'
    _description = 'Guida al Regime Forfettario'

    company_id = fields.Many2one(
        'res.company', string="Azienda", required=True,
        default=lambda self: self.env.company)
    is_forfettario = fields.Boolean(related='company_id.l10n_it_is_forfettario')
    inps_type = fields.Selection(related='company_id.l10n_it_forfettario_inps_type')
    rivalsa_inps = fields.Boolean(related='company_id.l10n_it_forfettario_rivalsa_inps')
    bollo_charge = fields.Boolean(related='company_id.l10n_it_forfettario_bollo_charge')
    reverse_charge = fields.Boolean(related='company_id.l10n_it_forfettario_reverse_charge')
    salvadanaio_journal_id = fields.Many2one(
        related='company_id.l10n_it_forfettario_salvadanaio_journal_id')

    module_version = fields.Char(string="Versione Installata", compute='_compute_about')
    changelog = fields.Html(string="Novità", compute='_compute_about', sanitize=False)

    # la dipendenza serve perché il valore arrivi anche al record non ancora
    # salvato che il menu apre
    @api.depends('company_id')
    def _compute_about(self):
        module = self.env['ir.module.module'].sudo().search(
            [('name', '=', 'l10n_it_forfettario')], limit=1)
        try:
            with file_open('l10n_it_forfettario/CHANGELOG.md', 'r') as handle:
                changelog = changelog_to_html(handle.read())
        except OSError:
            changelog = False
        for guide in self:
            guide.module_version = module.installed_version or module.latest_version
            guide.changelog = changelog

    def _compute_display_name(self):
        # Senza un nome il percorso in alto mostrerebbe "l10n_it_forfettario.guide,1".
        for guide in self:
            guide.display_name = (
                _("Versione e Novità") if self.env.context.get('forfettario_about')
                else _("Guida"))

    def action_open_settings(self):
        return {
            'type': 'ir.actions.act_window',
            'name': "Impostazioni",
            'res_model': 'res.config.settings',
            'view_mode': 'form',
            'target': 'current',
            'context': {'module': 'account', 'bin_size': False},
        }

    def action_new_invoice(self):
        return {
            'type': 'ir.actions.act_window',
            'name': "Fattura Cliente",
            'res_model': 'account.move',
            'view_mode': 'form',
            'target': 'current',
            'context': {'default_move_type': 'out_invoice'},
        }
