{
    'name': "Italia - Regime Forfettario",
    'summary': """
        Gestione avanzata per i professionisti e piccole imprese in Regime Forfettario in Italia.
        Stime di supporto: non sostituisce il commercialista.
    """,
    'description': """
        ATTENZIONE: questo modulo non sostituisce il commercialista. Imposte, contributi,
        scadenze e prospetti sono stime; per la dichiarazione dei redditi e per i versamenti
        valgono solo i dati del commercialista.

        Aggiunge configurazioni e automatismi per il Regime Forfettario:
        - Configurazione Coefficiente ATECO, Imposta Sostitutiva (5% o 15%).
        - Configurazione INPS (Gestione Separata, Artigiani e Commercianti).
        - Applicazione automatica della marca da bollo (2€ su fatture > 77,47€).
        - Inserimento automatico della dicitura di legge in fattura.
        - Natura IVA predefinita N2.2 (Non soggette - altri casi).
        - Dashboard "Salvadanaio" per previsioni tasse e netto reale.
        - Scadenziario Tasse: generazione automatica di saldi e acconti (imposta sostitutiva,
          INPS, diritto camerale) con stato di pagamento e alert sulle scadenze superate.
        - Lavori da Fatturare: registro delle entrate previste non ancora fatturate,
          conteggiate per cassa nell'anno di incasso previsto.
        - Quadro completo entrate/uscite previste dell'anno con liquidità e copertura tasse.
        - Rivalsa INPS 4% automatica in fattura (Gestione Separata).
        - Guardia sulle soglie di 85.000 € e 100.000 € già in fase di emissione fattura.
        - Promemoria automatici sulle scadenze fiscali in arrivo e su quelle scadute.
        - Simulatore "cosa succede se incasso di più".
        - Controllo dei requisiti di permanenza nel regime (redditi da lavoro dipendente,
          spese per personale) e scadenza dell'aliquota agevolata al 5%.
        - IVA in reverse charge sugli acquisti esteri: integrazione delle fatture di
          fornitori UE ed extra-UE e scadenze mensili di versamento (16 del mese successivo).
        - Principio di cassa reale ricavato dalle riconciliazioni bancarie.
        - Acconti con metodo storico o previsionale.
        - Conto salvadanaio dedicato con giroconto di accantonamento.
        - Deduzione dei contributi per maturazione o per cassa, esposte entrambe.
        - Grafici di andamento entrate/uscite e report PDF "Quadro Fiscale Annuale".
        - Suite di test automatici sugli invarianti fiscali del modulo.
        - Aliquote IVA per riga sulle fatture estere, cumulato verso gli 85.000 €,
          abbinamento dei versamenti F24 ai movimenti bancari.
        - Documento di integrazione TD17/TD18/TD19 delle fatture estere (senza invio SdI).
        - Ravvedimento operoso, rateazione di saldo e primo acconto, scadenze del bollo
          sulle fatture elettroniche, abbinamento degli addebiti F24 dell'estratto conto.
        - Prospetto per il quadro LM e pacchetto zip per il commercialista.
    """,
    'author': "MindContact",
    'maintainer': "MindContact",
    'website': "https://www.mindcontact.net",
    'category': 'Accounting/Localizations',
    'version': '18.0.1.0.1',
    'depends': ['account', 'mail', 'l10n_it', 'l10n_it_edi'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/legal_interest_data.xml',
        'data/product_data.xml',
        'data/ir_cron_data.xml',
        'data/ir_sequence_data.xml',
        'views/res_config_settings_views.xml',
        'views/inps_year_views.xml',
        'views/legal_interest_views.xml',
        'views/account_move_views.xml',
        'views/f24_views.xml',
        'views/tax_deadline_views.xml',
        'views/expected_revenue_views.xml',
        'views/regime_requirements_views.xml',
        'views/tax_simulator_views.xml',
        'views/set_aside_views.xml',
        'views/salvadanaio_setup_views.xml',
        'views/deadline_payment_views.xml',
        'views/ravvedimento_views.xml',
        'views/bank_match_views.xml',
        'views/statement_import_views.xml',
        'views/integration_doc_views.xml',
        'views/cash_flow_views.xml',
        'views/annual_report_views.xml',
        'report/annual_report_templates.xml',
        'report/integration_doc_templates.xml',
        'views/tax_dashboard_views.xml',
        'views/guide_views.xml',
    ],
    'images': ['static/description/guide/salvadanaio.png'],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
