# Documentazione Tecnica — Italia · Regime Forfettario

Modulo: `l10n_it_forfettario`
Versione: 18.0.1.0.1 · Odoo 18.0 · Licenza LGPL-3
Destinatari: sviluppatori Odoo, manutentori, integratori.

---

## 1. Struttura del modulo

```
l10n_it_forfettario/
├── __init__.py
├── __manifest__.py
├── .github/                        # test automatici (workflow `tests`), modelli di issue e pull request
├── data/
│   ├── product_data.xml            # prodotti "Marca da Bollo" e "Rivalsa INPS" (noupdate)
│   ├── ir_cron_data.xml            # cron promemoria scadenze e scadenze IVA reverse charge
│   ├── ir_sequence_data.xml        # numerazione dei documenti di integrazione
│   └── legal_interest_data.xml     # tassi di interesse legale di partenza (noupdate)
├── doc/
│   ├── documentazione_funzionale.md
│   ├── documentazione_tecnica.md
│   ├── guida_utente.md
│   └── installazione.md
├── models/
│   ├── __init__.py
│   ├── res_company.py              # parametri fiscali, costanti normative, motore di calcolo
│   ├── res_config_settings.py      # esposizione parametri in Impostazioni
│   ├── inps_year.py                # parametri INPS per anno (aliquota, quota fissa, minimale)
│   ├── account_move.py             # rivalsa, bollo, dicitura, compenso, guardia soglie, reverse charge
│   ├── tax_deadline.py             # scadenziario fiscale + promemoria + scadenze IVA
│   ├── expected_revenue.py         # lavori da fatturare
│   ├── regime_requirements.py      # requisiti di permanenza nel regime
│   ├── tax_simulator.py            # simulatore "cosa succede se"
│   ├── set_aside.py                # giroconto di accantonamento sul salvadanaio
│   ├── deadline_payment.py         # abbinamento versamenti ↔ movimenti bancari, registrazione dell'F24
│   ├── ravvedimento.py             # ravvedimento, calendario dei giorni lavorativi, interessi legali
│   ├── legal_interest.py           # tassi di interesse legale per anno
│   ├── instalment_plan.py          # rateazione
│   ├── bank_match.py               # abbinamento degli addebiti F24 a gruppi di scadenze
│   ├── statement_import.py         # importazione dei movimenti bancari
│   ├── salvadanaio_setup.py        # impostazione del conto salvadanaio
│   ├── integration_doc.py          # documento di integrazione TD17/TD18/TD19
│   ├── cash_flow.py                # vista SQL andamento entrate/uscite
│   ├── annual_report.py            # wizard del quadro fiscale annuale
│   ├── guide.py                    # guida integrata (testo nella vista)
│   └── tax_dashboard.py            # dashboard Salvadanaio
├── report/
│   ├── annual_report_templates.xml # action di stampa + template QWeb
│   └── integration_doc_templates.xml
├── security/
│   ├── security.xml                # regole multi-azienda
│   └── ir.model.access.csv
├── tests/                          # suite automatica (vedi §12)
│   ├── common.py                   # società di prova e helper condivisi
│   ├── test_compute_taxes.py
│   ├── test_cash_basis.py
│   ├── test_account_move.py
│   ├── test_reverse_charge.py
│   ├── test_tax_deadline.py
│   ├── test_expected_revenue.py
│   ├── test_dashboard.py
│   ├── test_reporting.py
│   └── …                           # elenco completo al §12
└── views/
    ├── res_config_settings_views.xml
    ├── account_move_views.xml
    ├── tax_deadline_views.xml
    ├── expected_revenue_views.xml
    ├── regime_requirements_views.xml
    ├── tax_simulator_views.xml
    ├── set_aside_views.xml
    ├── cash_flow_views.xml
    ├── annual_report_views.xml
    ├── tax_dashboard_views.xml
    └── guide_views.xml             # guida integrata, caricata per ultima
```

Modulo companion, in un repository separato: **`l10n_it_forfettario_sale`** — ponte fra `sale.order` e i lavori previsti, `auto_install`. Vedi §15.

Ordine di caricamento dichiarato in `__manifest__.py`: security → data → viste di configurazione → viste fattura → scadenze → lavori previsti → requisiti → simulatore → dashboard (la dashboard referenzia le action degli altri modelli) → guida (referenzia anche l'action della dashboard, quindi va per ultima).

Dipendenze: `account`, `mail`, `l10n_it`, `l10n_it_edi`. `mail` serve per attività e registro conversazioni sulle scadenze.

---

## 2. Architettura

Il principio guida è **una sola implementazione della formula fiscale**. Tutta la matematica vive su `res.company`; dashboard, scadenziario e simulatore sono consumatori.

Su `res_company.py` vivono anche le **costanti normative**, importate dagli altri moduli invece di essere riscritte:

```python
FORFETTARIO_THRESHOLD = 85000.0          # soglia di permanenza nel regime
FORFETTARIO_THRESHOLD_EXIT = 100000.0    # oltre questa soglia si esce subito
RIVALSA_INPS_RATE = 4.0                  # rivalsa gestione separata (%)
STARTUP_RATE_YEARS = 5                   # durata dell'aliquota al 5%
LIMITE_REDDITI_DIPENDENTE = 30000.0
LIMITE_SPESE_PERSONALE = 20000.0
IVA_ORDINARIA = 22.0                     # aliquota di default per l'integrazione
INTRA_EU_GOODS_THRESHOLD = 10000.0       # soglia annua acquisti intra-UE di beni
```

```
                    ┌──────────────────────────────────────────┐
                    │ res.company                              │
                    │  _l10n_it_forfettario_compute_taxes()    │  ← unica formula
                    │  _l10n_it_forfettario_cashed_revenue()   │
                    │  _l10n_it_forfettario_open_invoiced()    │  ← raccolta dati
                    │  _l10n_it_forfettario_open_bills()       │
                    │  _l10n_it_forfettario_liquidity()        │
                    └───────────────┬──────────────────────────┘
                                    │
              ┌─────────────────────┴───────────────────────┐
              ▼                                             ▼
  ┌───────────────────────────┐              ┌──────────────────────────────┐
  │ l10n_it_forfettario.      │  genera      │ l10n_it_forfettario.         │
  │ dashboard (TransientModel)├─────────────►│ tax.deadline (Model)         │
  │  _compute_dashboard()     │              │  _generate_for_year()        │
  └────────────┬──────────────┘              └──────────────────────────────┘
               │ legge
               ▼
  ┌──────────────────────────────┐
  │ l10n_it_forfettario.         │
  │ expected.revenue (Model)     │
  └──────────────────────────────┘
```

Regola per chi estende: **mai duplicare la formula**. Se serve una variante (es. cassa professionale diversa), estendere `_l10n_it_forfettario_compute_taxes` in override e restituire lo stesso dizionario.

---

## 3. Estensioni dei modelli core

### 3.1 `res.company`

Campi di configurazione:

| Campo | Tipo | Default |
|---|---|---|
| `l10n_it_is_forfettario` | Boolean | False |
| `l10n_it_forfettario_ateco_coef` | Float | 67.0 |
| `l10n_it_forfettario_imposta_rate` | Selection `5`/`15` | `15` |
| `l10n_it_forfettario_inps_type` | Selection `gestione_separata`/`commercianti` | `gestione_separata` |
| `l10n_it_forfettario_inps_rate` | Float | 26.07 |
| `l10n_it_forfettario_inps_fixed` | Float | 0.0 |
| `l10n_it_forfettario_inps_minimale` | Float | 18415.0 |
| `l10n_it_forfettario_inps_reduction` | Boolean | False |
| `l10n_it_forfettario_rivalsa_inps` | Boolean | False |
| `l10n_it_forfettario_diritto_camerale` | Float | 0.0 |
| `l10n_it_forfettario_data_inizio_attivita` | Date | — |
| `l10n_it_forfettario_reminder_days_first` | Integer | 15 |
| `l10n_it_forfettario_reminder_days_second` | Integer | 5 |
| `l10n_it_forfettario_reverse_charge` | Boolean | False |
| `l10n_it_forfettario_rc_vat_rate` | Float | 22.0 |
| `l10n_it_forfettario_cash_basis` | Selection `payment`/`invoice_date` | `payment` |
| `l10n_it_forfettario_deduction_basis` | Selection `maturato`/`versato` | `maturato` |
| `l10n_it_forfettario_acconto_split` | Selection `50_50`/`40_60` | `50_50` |
| `l10n_it_forfettario_salvadanaio_journal_id` | Many2one `account.journal` | — |

#### `_l10n_it_forfettario_compute_taxes(revenue, inps_deductible=None)`

Motore di calcolo puro: nessun accesso al database oltre ai parametri della società, nessun effetto collaterale. Richiede un singolo record (`ensure_one`).

`inps_deductible` sostituisce i contributi *maturati* nella sola deduzione dall'imponibile; `None` mantiene il maturato. Serve al criterio per cassa (§4.4 della funzionale) senza duplicare la formula: la matematica resta una, cambia un solo addendo.

Ritorna:

```python
{
    'revenue': float,             # fatturato passato in input, arrotondato
    'taxable': float,             # imponibile = revenue × coefficiente ATECO
    'inps_fixed': float,          # quota fissa (solo Artigiani e Commercianti)
    'inps_variable': float,       # quota percentuale / eccedenza minimale
    'inps': float,                # fixed + variable
    'inps_deductible': float,     # quanto è stato dedotto (maturato o versato)
    'taxable_for_imposta': float, # max(0, taxable − inps_deductible)
    'imposta': float,             # base × aliquota sostitutiva
    'total_taxes': float,         # inps + imposta
    'net': float,                 # revenue − total_taxes
}
```

Tutti i valori sono arrotondati a 2 decimali. La riduzione del 35% si applica sia alla quota fissa sia all'eccedenza.

#### Helper di raccolta dati

| Metodo | Ritorna | Dominio |
|---|---|---|
| `_l10n_it_forfettario_cashed_revenue(year)` | float | Dispatcher sul criterio configurato in `l10n_it_forfettario_cash_basis` |
| `_l10n_it_forfettario_cashed_revenue_by_payment(year)` | float | Criterio corretto: compenso pro quota sugli incassi riconciliati nell'anno |
| `_l10n_it_forfettario_cashed_revenue_by_date(year)` | float | Criterio storico: fatture `posted`, `payment_state in (paid, in_payment, reversed)`, `invoice_date` nell'anno |
| `_l10n_it_forfettario_inps_params(year)` | dict | `rate`, `fixed`, `minimale` dell'anno: riga di `l10n_it_forfettario.inps.year` se esiste, altrimenti i campi dell'azienda. `_compute_taxes` accetta `year` e passa da qui |
| `_l10n_it_forfettario_cashed_prior_years(year)` | float | Quota dell'incassato dell'anno da fatture datate prima (`prior_years_only=True` sul criterio per incasso; zero con data documento). Alimenta `revenue_prior_years` in dashboard |
| `_l10n_it_forfettario_cashed_amounts(year)` | dict | `{account.move: importo incassato}` dalle `account.partial.reconcile` con `max_date` nell'anno |
| `_l10n_it_forfettario_open_invoiced(year)` | float | Fatture attive `posted`, `payment_state in (not_paid, partial)`; compenso × (residuo / totale) |
| `_l10n_it_forfettario_open_bills(year)` | float | Fatture passive `posted` non pagate; residuo con segno invertito per le note di credito |
| `_l10n_it_forfettario_journal_balance(journals)` | float | `_read_group` sui movimenti dei conti predefiniti dei registri indicati, `parent_state = posted` |
| `_l10n_it_forfettario_liquidity()` | float | Saldo di tutti i registri `bank`/`cash` |
| `_l10n_it_forfettario_salvadanaio_balance()` | float | Saldo del solo registro dedicato; 0 se non configurato |
| `_l10n_it_forfettario_inps_paid(year)` | float | Scadenze INPS `paid` con `payment_date` nell'anno solare |
| `_l10n_it_forfettario_deduction_amount(year)` | float / None | Contributi deducibili secondo il criterio configurato; `None` = maturato |
| `_l10n_it_forfettario_year_domain(year, field)` | domain | Utility per il filtro anno solare |
| `_l10n_it_forfettario_forecast_revenue(year)` | dict | Composizione delle entrate previste: `cashed`, `invoiced_open`, `unbilled`, `unbilled_weighted`, `unbilled_count`, `total`. **Punto unico di verità** per dashboard e simulatore |
| `_l10n_it_forfettario_invoiced_revenue(year, exclude_move_ids)` | float | Compenso fatturato dell'anno a prescindere dall'incasso; usato dalla guardia sulle soglie |
| `_l10n_it_forfettario_startup_info(year)` | dict | `last_year`, `is_last_year`, `expired` per l'aliquota agevolata al 5% |
| `_l10n_it_forfettario_reverse_charge_bills(year, kind, area, only_flagged)` | recordset | Fatture passive `posted` dell'anno rilevanti per il reverse charge; con `only_flagged=False` ignora il flag e filtra solo per tipo/area |
| `_l10n_it_forfettario_reverse_charge_vat(year)` | float | Somma dell'IVA da integrare sulle fatture estere dell'anno |
| `_l10n_it_forfettario_intra_eu_goods(year)` | float | Cumulato degli acquisti intra-UE di **beni**, per la soglia dei 10.000 € |

**Cassa reale: perché si parte dalle riconciliazioni.** Interrogare le fatture e chiedersi *quando sono state pagate* costringe a scandire tutto l'archivio, perché una fattura di tre anni fa può essere incassata oggi. Partendo invece da `account.partial.reconcile` filtrate per `max_date` nell'anno, il costo è proporzionale ai movimenti dell'anno, non allo storico. Si tengono solo le righe su conti `asset_receivable` di fatture cliente: gli altri abbinamenti (fornitori, giroconti) non sono ricavi.

Il compenso si ripartisce pro quota — `incassato / totale documento` — perché `l10n_it_forfettario_taxable_revenue` è l'imponibile pieno e un incasso parziale ne rappresenta solo una frazione.

### 3.2 `account.move`

| Membro | Tipo | Note |
|---|---|---|
| `l10n_it_is_forfettario` | Boolean related | Da `company_id` |
| `l10n_it_forfettario_taxable_revenue` | Monetary computed | Imponibile netto bollo (rivalsa inclusa), negativo per le note di credito; valuta `company_currency_id` |
| `l10n_it_forfettario_threshold_state` | Selection computed | `ok`, `near`, `over`, `exit` |
| `l10n_it_forfettario_threshold_message` | Char computed | Testo semplice, usato nel popup di avvertimento |
| `l10n_it_forfettario_threshold_alert` | Html computed | Stesso messaggio come banner colorato (`Markup`), mostrato nel form |
| `l10n_it_forfettario_year_invoiced` | Monetary computed | Fatturato dell'anno incluso il documento corrente |
| `_onchange_forfettario_auto_lines()` | onchange | Applica rivalsa e bollo, poi restituisce l'avviso di soglia |
| `_forfettario_apply_rivalsa_inps()` | helper | Crea, aggiorna o rimuove la riga di rivalsa 4% |
| `_forfettario_apply_marca_da_bollo()` | helper | Attorno a 77,47 € allinea `l10n_it_stamp_duty` (Dati Bollo) e, se `l10n_it_forfettario_bollo_charge` è attivo sull'azienda, crea o rimuove la riga bollo. Non fa nulla se `_forfettario_oca_stamp()` è vero |
| `l10n_it_forfettario.salvadanaio.setup` | wizard | Sceglie il conto salvadanaio dalla dashboard (gruppo `account.group_account_manager`, scrittura su `res.company` con `sudo`) e, se indicato un saldo già presente, prepara il giroconto in bozza tramite `set.aside` |
| `_forfettario_oca_stamp()` | helper | Vero se è installato OCA `l10n_it_account_stamp` (campo `l10n_it_account_stamp_is_stamp_duty_applied` su `account.move`): in quel caso il bollo è suo |
| `_forfettario_bollo_lines()` | helper | Righe di bollo del documento, nostre e del modulo OCA: escluse da compenso, base della rivalsa e base del bollo |
| `_forfettario_bollo_base()` | helper | Totale del documento escluso il bollo, su cui si misura la soglia |
| `_forfettario_auto_line_taxes()` | helper | Imposta delle righe automatiche: quella della prima riga di compenso che ne ha una, nessuna altrimenti |
| `_l10n_it_forfettario_legal_note(invoice_date)` | helper | Dicitura valida alla data del documento: `LEGAL_NOTE_L190` fino al 31/12/2026, `LEGAL_NOTE_TU` da `LEGAL_NOTE_TU_START` (01/01/2027) |
| `create()` | override | Inserisce la dicitura di legge in `narration` se assente |
| `_post()` | override | Sostituisce la dicitura dell'altro periodo se la data del documento è cambiata dopo la creazione |
| `l10n_it_forfettario_rc_area` | Selection computed **store** | `domestic` / `eu` / `extra`, dal paese del fornitore; indicizzato |
| `l10n_it_forfettario_rc_kind` | Selection computed **store**, `readonly=False` | `service` / `goods`; proposto `service` sui fornitori esteri |
| `l10n_it_forfettario_reverse_charge` | Boolean computed **store**, `readonly=False` | Proposto solo per i servizi esteri; modificabile a mano |
| `l10n_it_forfettario_rc_vat_rate` | Float computed **store**, `readonly=False` | Default dalla società |
| `l10n_it_forfettario_rc_base` | Monetary computed **store** | Imponibile convertito in valuta aziendale, negativo per le note di credito |
| `l10n_it_forfettario_rc_vat_amount` | Monetary computed **store** | **Somma delle righe**, non `base × aliquota` |
| `l10n_it_forfettario_rc_mixed_rates` | Boolean computed **store** | Vero quando le righe non hanno tutte la stessa aliquota |
| `l10n_it_forfettario_rc_deadline_id` | Many2one `tax.deadline` | `ondelete='set null'`, valorizzato dal generatore |
| `l10n_it_forfettario_integration_doc_id` | Many2one `integration.doc` | Documento di integrazione della fattura |
| `_l10n_it_forfettario_rc_convert(amount)` | helper | Conversione in valuta aziendale con segno per le note di credito |
| `_onchange_forfettario_rc_vat_rate()` | onchange | Riallinea l'aliquota di tutte le righe quando cambia quella del documento |
| `_l10n_it_forfettario_eu_country_ids()` | helper `@api.model` | `set` degli id paese di `base.europe` |

Costanti locali: `BOLLO_THRESHOLD = 77.47`, `BOLLO_AMOUNT = 2.00`, `THRESHOLD_WARNING_RATIO = 0.90`.

**Ordine di applicazione delle righe automatiche.** La rivalsa va calcolata *prima* del bollo, perché concorre al totale del documento su cui il bollo si misura. La base della rivalsa esclude sia la rivalsa stessa sia il bollo; la base del bollo esclude solo il bollo.

`l10n_it_forfettario_taxable_revenue` è **non memorizzato**: dipende da `invoice_line_ids.price_subtotal` e viene ricalcolato a ogni lettura. È il campo su cui si basano tutti gli aggregati del modulo. Se il volume di fatture rende costoso l'aggregato, valutarne la memorizzazione (`store=True`) — richiede una migrazione dei dati esistenti.

`_compute_l10n_it_forfettario_threshold` esegue una `search` sulle fatture dell'anno a ogni ricalcolo, escludendo il documento corrente tramite `move._origin.ids` (mai `move.ids`: su un record non salvato sarebbe un `NewId` e il dominio SQL esploderebbe).

**Performance.** Essendo non memorizzati, questi campi si calcolano solo quando vengono letti — cioè nel form. Non inserirli in viste elenco: significherebbe una `search` per riga.

**Campi del reverse charge: perché memorizzati.** Al contrario dei precedenti, i campi `rc_*` sono `store=True` perché il generatore delle scadenze e gli aggregati della dashboard ci fanno `search` e somme sopra. Conseguenza pratica: al primo aggiornamento del modulo Odoo li ricalcola su tutte le fatture fornitore esistenti. Quelli con `readonly=False` conservano il valore impostato a mano finché una dipendenza non cambia — è il compromesso Odoo standard fra proposta automatica e correzione manuale.

`_compute_l10n_it_forfettario_rc_amounts` converte l'imponibile in valuta aziendale con `currency_id._convert(...)` alla data documento: le fatture dei fornitori cloud arrivano spesso in valuta estera.

#### `account.move.line`

| Campo | Tipo | Note |
|---|---|---|
| `l10n_it_forfettario_rc_vat_rate` | Float computed **store**, `readonly=False` | Eredita dal documento finché è a zero; una volta impostata resta |
| `l10n_it_forfettario_rc_vat_amount` | Monetary computed **store** | `price_subtotal` convertito × aliquota di riga |

**Perché per riga.** Un'unica fattura estera può contenere operazioni ad aliquote diverse. Calcolare l'imposta sul totale e poi ripartirla darebbe centesimi diversi da quelli esposti dal fornitore: si calcola per riga e si somma. Le righe non-prodotto (note, sezioni) sono escluse.

L'ereditarietà dell'aliquota è a senso unico — dal documento alla riga — e scatta solo quando la riga è ancora a zero. Perché cambiare l'aliquota del documento riallinei anche le righe già valorizzate serve l'onchange `_onchange_forfettario_rc_vat_rate`: senza, il campo di riga resterebbe indietro.

### 3.3 `res.config.settings`

Solo campi `related` verso `res.company` con `readonly=False`. Nessuna logica: le impostazioni sono per società.

---

## 4. Modello `l10n_it_forfettario.tax.deadline`

`_name = 'l10n_it_forfettario.tax.deadline'` · `_inherit = ['mail.thread', 'mail.activity.mixin']` · `_order = 'date_due asc, id asc'` · modello persistente.

### 4.1 Campi

| Campo | Tipo | Note |
|---|---|---|
| `name` | Char, obbligatorio | Descrizione della scadenza |
| `company_id` | Many2one `res.company`, obbligatorio, indicizzato | Default: azienda corrente |
| `currency_id` | Many2one related | Valuta della società |
| `year` | Integer, obbligatorio, indicizzato | **Anno di competenza**, non di pagamento |
| `tax_type` | Selection, indicizzato | `imposta_saldo`, `imposta_acconto_1`, `imposta_acconto_2`, `inps_saldo`, `inps_acconto_1`, `inps_acconto_2`, `inps_fisso`, `diritto_camerale`, `iva_reverse_charge`, `other` |
| `date_due` | Date, obbligatorio, indicizzato | Scadenza di pagamento |
| `amount` / `amount_paid` | Monetary | Dovuto e versato |
| `amount_residual` | Monetary computed **store** | `max(0, amount − amount_paid)` |
| `state` | Selection, indicizzato | `draft`, `confirmed` (default), `paid`, `cancelled` |
| `payment_date`, `payment_ref` | Date, Char | Dati del versamento (riferimento F24) |
| `move_id` | Many2one `account.move` | Registrazione contabile facoltativa |
| `note` | Text | Note del calcolo, precompilate se generata |
| `auto_generated` | Boolean | Discriminante per la rigenerazione |
| `user_id` | Many2one `res.users` | Responsabile: destinatario dei promemoria |
| `is_overdue` | Boolean computed, **searchable** | `date_due < oggi and state == 'confirmed'` |
| `days_to_due` | Integer computed | Giorni rimanenti (negativi se scaduta) |
| `reminder_first_sent`, `reminder_second_sent`, `reminder_overdue_sent` | Boolean, `copy=False` | Anti-duplicato dei promemoria |
| `rc_move_ids` | One2many `account.move` | Inverso di `l10n_it_forfettario_rc_deadline_id`: fatture estere confluite nella scadenza |

`name`, `date_due`, `amount` e `state` sono tracciati (`tracking=True`) nel registro conversazioni.

`is_overdue` è calcolato e non memorizzato: nessun cron è necessario. La ricercabilità è garantita da `_search_is_overdue`, che traduce il filtro in un dominio su `date_due` e `state`; operatori diversi da `=` / `!=` sollevano `UserError`.

### 4.2 Azioni

`action_confirm()`, `action_mark_paid()` (imposta stato, importo versato pari al dovuto e data odierna se assente), `action_reset_draft()`, `action_cancel()`.

### 4.3 Generazione automatica

```python
self.env['l10n_it_forfettario.tax.deadline']._generate_for_year(company, year, revenue=None)
```

* Firma: `_generate_for_year(company, year, revenue=None, acconto_revenue=None)`.
* `revenue=None` → usa `_l10n_it_forfettario_cashed_revenue(year)`.
* `acconto_revenue` attiva il **metodo previsionale**: gli acconti si calcolano su quella base, il saldo resta sul consuntivo. Le note delle scadenze generate lo dichiarano.
* La deduzione dei contributi segue `_l10n_it_forfettario_deduction_amount(year)`.
* Calcola le imposte con `_l10n_it_forfettario_compute_taxes(..., year=year)`; gli acconti INPS con `year=year + 1` (parametri dell'anno a cui si riferiscono).
* `_acconti_versati(company, year, tax_types)` somma gli acconti registrati sull'anno di competenza `year - 1` (versato se pagati, dovuto se aperti, annullati esclusi); `_saldo_e_acconti(dovuto, versati, acconti)` restituisce il saldo netto e, in caso di credito, gli acconti ridotti a partire dal primo.
* **Elimina** solo i record con `auto_generated = True` e stato in `('draft', 'confirmed')` per quella società e anno di competenza, **escluse** le scadenze `iva_reverse_charge`, che hanno un generatore proprio (§4.5).
* Crea le nuove scadenze in un'unica `create()` multi-record.
* Ritorna il recordset creato (vuoto se non c'è nulla da generare).

Costanti di regolazione in testa al file — **modificare qui, mai inline**:

```python
IMPOSTA_ACCONTO_MIN = 51.65          # soglia sotto la quale non è dovuto acconto
IMPOSTA_ACCONTO_UNICA_MAX = 257.52   # sotto questa soglia acconto in unica rata
IMPOSTA_ACCONTO_SPLIT = {            # scelta in azienda: l10n_it_forfettario_acconto_split
    '50_50': (0.50, 0.50),           # due rate uguali (art. 58 DL 124/2019), default
    '40_60': (0.40, 0.60),
}
INPS_ACCONTO_PERC = 0.80             # Gestione Separata
INPS_ACCONTO_PERC_COMMERCIANTI = 1.0 # Artigiani e Commercianti
```

Le date sono costruite con `datetime.date` a partire dall'anno di competenza: saldi e acconti su `year + 1`, rate fisse INPS su `year` (l'ultima su `year + 1`).

### 4.4 Promemoria automatici

`_cron_deadline_reminder()` gira ogni giorno (cron `ir_cron_forfettario_deadline_reminder`, `noupdate="1"`) sulle scadenze `confirmed` di aziende in regime forfettario:

* `days < 0` → promemoria di ritardo, se `reminder_overdue_sent` è falso;
* `days <= reminder_days_second` → secondo promemoria; imposta **entrambi** i flag, perché a quel punto il primo avviso non ha più senso;
* `days <= reminder_days_first` → primo promemoria.

Ogni promemoria è un'attività `mail.mail_activity_data_todo` assegnata a `user_id` (o all'utente corrente), creata da `_schedule_reminder()`.

`write()` azzera i tre flag quando cambia `date_due` o quando la scadenza torna in `draft`/`confirmed`: spostare una scadenza fa ripartire il ciclo di avvisi. Attenzione a non scrivere `state` insieme ai flag nello stesso `write`, altrimenti l'azzeramento li sovrascrive.

### 4.5 Scadenze IVA in reverse charge

```python
self.env['l10n_it_forfettario.tax.deadline']._generate_reverse_charge(company, year)
```

* Esce subito se `company.l10n_it_forfettario_reverse_charge` è falso.
* Legge le fatture con `_l10n_it_forfettario_reverse_charge_bills(year)`, le raggruppa per **mese di `invoice_date`** e somma `l10n_it_forfettario_rc_vat_amount`.
* Elimina solo le proprie scadenze automatiche ancora aperte (`tax_type = 'iva_reverse_charge'`), lasciando intatte quelle di imposte e contributi.
* Crea una scadenza per mese con `date_due` al giorno `IVA_RC_DUE_DAY` (16) del mese successivo; dicembre scade a gennaio dell'anno seguente.
* Valorizza `l10n_it_forfettario_rc_deadline_id` sulle fatture confluite, così il legame è navigabile nei due sensi.
* Salta i mesi con importo netto ≤ 0 (note di credito che azzerano il mese).

L'etichetta del mese viene da `format_date(self.env, date(year, month, 1), date_format='LLLL yyyy')`: nome del mese localizzato, niente elenchi di stringhe cablate.

`_cron_generate_reverse_charge()` (cron `ir_cron_forfettario_reverse_charge`, giornaliero) rigenera l'anno corrente per tutte le società con la funzione attiva; a gennaio rigenera anche l'anno precedente, perché le fatture di dicembre scadono il 16 gennaio e possono essere registrate in ritardo.

---

## 5. Modello `l10n_it_forfettario.expected.revenue`

`_order = 'date_expected_payment asc, id asc'` · modello persistente.

### 5.1 Campi

| Campo | Tipo | Note |
|---|---|---|
| `name` | Char, obbligatorio | Descrizione del lavoro |
| `company_id`, `currency_id`, `partner_id` | Many2one | Società, valuta related, cliente |
| `amount` | Monetary, obbligatorio | Compenso previsto |
| `probability` | Float, default 100 | Vincolo 0-100 (`ValidationError`) |
| `amount_weighted` | Monetary computed **store** | `amount × probability / 100` |
| `date_expected_invoice` | Date, obbligatorio | Default: oggi |
| `payment_term_days` | Integer, default 30 | Alimenta l'onchange sulla data di incasso |
| `date_expected_payment` | Date, obbligatorio | Default: oggi; **determina l'anno d'imposta** |
| `year` | Integer computed **store**, indicizzato | Anno di `date_expected_payment` |
| `state` | Selection, indicizzato | `draft`, `confirmed`, `invoiced`, `cancelled` |
| `invoice_id` | Many2one `account.move`, readonly, `copy=False` | Fattura collegata |
| `invoice_payment_state` | Selection related | Stato di pagamento della fattura |
| `note` | Text | Note libere |

`year` e `amount_weighted` sono memorizzati perché usati nei domini di ricerca e negli aggregati.

### 5.2 Azioni

* `action_confirm()`, `action_reset_draft()`, `action_cancel()` — transizioni di stato; i record già fatturati sono protetti.
* `action_create_invoice()` — crea una `account.move` di tipo `out_invoice` in bozza con una riga pari al compenso; solleva `UserError` se manca il cliente o se esiste già una fattura collegata. Ritorna la form della fattura (record singolo) o la lista (selezione multipla).
* `action_open_invoice()` — apre la fattura collegata.
* `_get_year_domain(company, year)` — dominio riutilizzabile: stato in `('draft', 'confirmed')` e incasso previsto nell'anno solare. **È il punto unico di verità** per stabilire cosa entra nelle previsioni.

---

## 6. Modello `l10n_it_forfettario.requirements`

`_order = 'year desc, id desc'` · modello persistente · una scheda per azienda e anno (`_sql_constraints`: `unique(company_id, year)`).

| Campo | Tipo | Note |
|---|---|---|
| `company_id`, `currency_id`, `year` | Many2one, related, Integer | Chiave logica azienda + anno |
| `employee_income` | Monetary | Redditi da lavoro dipendente o pensione |
| `employee_income_ceased` | Boolean | Rapporto cessato: disapplica il limite dei 30.000 € |
| `staff_costs` | Monetary | Spese lorde per personale e collaboratori |
| `employee_income_alert`, `staff_costs_alert`, `has_alert` | Boolean computed | Superamento dei limiti |
| `note` | Text | Annotazioni |

`_get_for_year(company, year)` ritorna la scheda dell'anno o un recordset vuoto: è il metodo usato dalla dashboard, che crea il record solo su richiesta esplicita dell'utente.

I limiti arrivano dalle costanti `LIMITE_REDDITI_DIPENDENTE` e `LIMITE_SPESE_PERSONALE`. `display_name` è calcolato (`_compute_display_name`) come "Requisiti Regime <anno>": il modello non ha campo `name`.

---

## 7. Modello `l10n_it_forfettario.simulator`

`TransientModel`: nessuna persistenza, nessun effetto sui dati.

Input: `company_id`, `year`, `base_type` (`cashed` | `forecast`), `extra_revenue`.

Output calcolato da `_compute_simulation`: valori di partenza (`base_revenue`, `base_taxes`, `base_net`), scenario simulato (`simulated_*`), differenze (`delta_taxes`, `delta_net`, `effective_rate`) e soglie (`threshold_left`, `threshold_state`).

Il metodo è una pura composizione: `_l10n_it_forfettario_forecast_revenue` per la base e due chiamate a `_l10n_it_forfettario_compute_taxes` (con e senza incasso extra). Nessuna regola fiscale è riscritta qui — se ne servisse una, va aggiunta al motore su `res.company`.

`effective_rate` è protetto dalla divisione per zero quando `extra_revenue` è nullo.

---

## 7bis. Modelli di supporto

### 7bis.1 `l10n_it_forfettario.set.aside`

`TransientModel`. Campi: `company_id`, `date`, `amount`, `reference`, `journal_source_id`, `journal_dest_id` (default: il registro salvadanaio della società).

`action_create_move()` crea un `account.move` di tipo `entry` nel registro di destinazione, con due righe: dare sul conto salvadanaio, avere sul conto di origine. **Resta in bozza**: il modulo non conferma mai un movimento di denaro reale. Solleva `UserError` se manca un conto predefinito o se origine e destinazione coincidono.

Il dominio sui registri filtra per tipo `bank`/`cash` e basta: aggiungere `('company_id', '=', company_id)` romperebbe la vista per gli utenti senza il gruppo multi-società, che non ricevono quel campo nell'arch.

### 7bis.1bis `l10n_it_forfettario.deadline.payment`

`TransientModel` di abbinamento fra una scadenza e un movimento bancario già registrato.

`tax.deadline._find_candidate_payments()` propone le righe su conti di banca e cassa con `credit > 0` (uscita), `parent_state = posted`, data entro `MATCH_WINDOW_DAYS` (45) dalla scadenza, escludendo i movimenti già collegati ad altre scadenze. Limite di 50 righe: è un suggerimento, non un motore di riconciliazione.

`action_apply()` somma l'importo a `amount_paid`, riporta data e riferimento, collega `move_id` e chiude la scadenza **solo** a copertura raggiunta. Il modulo non crea pagamenti: riconosce quelli che esistono.

Con `register_move` attivo e senza `move_line_id`, `_create_payment_move()` crea e conferma la registrazione (dare `account_id`, avere conto predefinito di `journal_id`) e ricorda il conto in `res.company.l10n_it_forfettario_tax_account_id`.

### 7bis.1ter `l10n_it_forfettario.integration.doc`

Modello persistente, un record per fattura estera (`_sql_constraints` su `move_id`). Numerazione da `ir.sequence` con codice `l10n_it_forfettario.integration.doc`, prefisso `INT/%(year)s/`.

Il tipo documento è calcolato e modificabile:

| Costante | Valore | Caso |
|---|---|---|
| `TD_SERVIZI` | `TD17` | Servizi esteri, UE ed extra-UE |
| `TD_BENI_INTRA_UE` | `TD18` | Beni intracomunitari |
| `TD_BENI_ART17` | `TD19` | Beni già in Italia da soggetto estero |

**Confine di responsabilità.** Il modello produce un PDF con i dati dell'integrazione. Non costruisce il file XML, non tocca `l10n_it_edi`, non trasmette allo SdI. È una scelta: emettere un documento fiscale sbagliato costa più che non emetterlo. Chi volesse aggiungere la trasmissione parta da qui e lo dichiari nei tre documenti.

### 7bis.2 `l10n_it_forfettario.cash.flow`

Vista SQL in sola lettura (`_auto = False`, `init()` con `tools.drop_view_if_exists`). Quattro sorgenti in `UNION ALL`, con `ROW_NUMBER()` a fabbricare la chiave primaria:

| `flow_type` | Sorgente | Segno |
|---|---|---|
| `invoice` | Righe prodotto delle fatture cliente `posted`, escluso il prodotto bollo | + |
| `expected` | `expected.revenue` in `draft`/`confirmed`, importo **ponderato** | + |
| `tax` | `tax.deadline` non annullate, importo dovuto | − |
| `bill` | Fatture fornitore `posted` non pagate, residuo | − |

Il prodotto bollo si esclude con una sottoselect su `ir_model_data`: l'id del record dati non è noto a priori e non va cablato.

Non contiene logica fiscale — solo aggregazione. Se serve un indicatore nuovo, va calcolato su `res.company` e letto da qui, non riscritto in SQL.

**Cumulato verso la soglia.** `amount_cumulative` e `threshold_left` sono window function `SUM(...) FILTER (WHERE flow_type = 'invoice') OVER (PARTITION BY company_id, year ORDER BY date, flow_type)`. Valorizzate sulle sole righe `invoice`: sommare scadenze e lavori previsti al progressivo darebbe un numero che non corrisponde a nulla di normativo. La soglia arriva dalla costante `FORFETTARIO_THRESHOLD`, interpolata nel DDL — non è un valore cablato in SQL.

### 7bis.3 `l10n_it_forfettario.annual.report`

`TransientModel` di stampa. `_get_report_data()` compone il dizionario passato al template QWeb; non calcola nulla di proprio, chiama gli helper di `res.company`. Include le etichette dei criteri attivi (cassa e deduzione), senza le quali i numeri non sono interpretabili.

Il template `report_annual_document` e l'`ir.actions.report` stanno in `report/annual_report_templates.xml`, caricato **prima** delle viste della dashboard perché quest'ultima ne referenzia l'action.

`_get_declaration_data(revenue)` produce i numeri del quadro LM (e RR): ricalcola l'imposta con `inps_deductible` = contributi versati, indipendentemente dal criterio dell'azienda. `_package_files()` ritorna `{percorso: bytes}` dello zip; `action_download_package()` lo salva in un `ir.attachment` legato al wizard (sparisce col vacuum dei transient) e lo scarica.

### 7bis.3bis Wizard sulle scadenze

| Modello | File | Cosa fa |
|---|---|---|
| `l10n_it_forfettario.ravvedimento` | `models/ravvedimento.py` | `sanction_rate(date_due, payment_date)` e `legal_interest(amount, da, a)` sono funzioni di modulo, senza ORM; `LEGAL_INTEREST` è la tabella dei tassi per anno, da aggiornare ogni dicembre. `action_apply()` crea una scadenza `ravvedimento`. |
| `l10n_it_forfettario.instalment.plan` | `models/instalment_plan.py` | `instalment_dates(first, n)` e `instalment_rate(first, due)`; `action_apply()` riscrive la scadenza come prima rata, copia le altre e crea le scadenze `interessi`. |
| `l10n_it_forfettario.bank.match` | `models/bank_match.py` | `_parse_movements()` → `_match()` (combinazioni di scadenze aperte di pari importo) → `action_preview()` / `action_apply()`. |

| `l10n_it_forfettario.statement.import` | `models/statement_import.py` | `_read_rows()` (openpyxl, xlrd o csv) → `_parse()` (riconosce le intestazioni, ritorna `(data, importo, descrizione)`) → `_split_new()` (separa i movimenti già in contabilità) → `action_preview()` / `action_import()` su `account.bank.statement.line`. |
| `l10n_it_forfettario.salvadanaio.setup` | `models/salvadanaio_setup.py` | Collega il registro salvadanaio all'azienda e prepara il giroconto del saldo iniziale. |

**Archivio F24.** `l10n_it_forfettario.f24` (`models/f24.py`): `deadline_ids` è l'inverso di `tax.deadline.f24_id` (`ondelete='set null'`); `attachment_ids` usa `many2many_binary` e `_claim_attachments()` lega i file al record dopo `create`/`write`. `annual.report._package_files()` aggiunge la cartella `F24`.

**Calendario.** In `models/ravvedimento.py`: `is_business_day()`, `next_business_day()` e `fiscal_due_date()` (regola del 20 agosto più slittamento). `TaxDeadline._prepare_deadline_vals()` passa ogni data da `fiscal_due_date()`: è l'unico punto da cui nascono le scadenze generate.

**Tassi legali.** `l10n_it_forfettario.legal.interest` (`year`, `rate`); `_rates()` unisce la tabella ai valori di partenza `LEGAL_INTEREST` e viene passato a `legal_interest(..., rates=)`.

**Dashboard.** `_payment_calendar(company, year, coverage)` ritorna la tabella HTML e la quota mensile; `res.company._l10n_it_forfettario_config_issues(year)` elenca gli avvisi di configurazione. `account.move._invoice_paid_hook()` crea il promemoria di accantonamento.

`TaxDeadline._generate_bollo(company, year)` genera le scadenze `bollo`; `EXTRA_TYPES` elenca i tipi che `_generate_for_year` non crea né cancella.

Su `account.move`: `l10n_it_forfettario_set_aside_suggested` (compenso × `res.company._l10n_it_forfettario_effective_rate(anno)`) e `l10n_it_forfettario_withholding_warning` (imposta negativa o con `l10n_it_withholding_type` su una fattura fornitore).

### 7bis.4 `l10n_it_forfettario.guide`

`TransientModel` della guida integrata (*Fatturazione → Forfettario → Guida*). Il testo sta tutto in `views/guide_views.xml`, in un notebook; il modello espone in sola lettura, via `related` sull'azienda, i flag che servono ad adattarlo (`is_forfettario`, `inps_type`, `rivalsa_inps`, `bollo_charge`, `reverse_charge`, `salvadanaio_journal_id`) e due azioni: `action_open_settings()` e `action_new_invoice()`. Gli altri pulsanti sono `type="action"` sulle action del modulo: per questo `guide_views.xml` è l'**ultimo** file dati del manifest.

Chi cambia un comportamento descritto nella guida aggiorna la vista nello stesso commit, come per `doc/guida_utente.md`.

---

La pagina *Versione e Novità* usa lo stesso modello con una seconda vista: `module_version` viene da `ir.module.module`, `changelog` da `CHANGELOG.md` reso in HTML da `changelog_to_html()` (titoli, elenchi, grassetto, corsivo, codice).

## 8. Modello `l10n_it_forfettario.dashboard`

`TransientModel`: nessuna persistenza, ricalcolo a ogni apertura. Il vacuum di Odoo ripulisce i record.

### 8.1 Parametri di input

`company_id`, `year`, `forecast_basis` (`cashed` | `forecast`, default `forecast`).

### 8.2 Calcolo

Tutti gli indicatori sono prodotti da un unico metodo `_compute_dashboard`, con `@api.depends('company_id', 'year', 'forecast_basis')`, in otto fasi:

1. **Consuntivo** — incassato dell'anno e imposte relative.
2. **Entrate previste** — fatture emesse aperte + lavori previsti (nominale, ponderato, conteggio); totale previsto.
3. **Previsione fiscale** — imposte sulla base scelta; `monthly_set_aside = total_taxes / mesi_rimanenti`, dove i mesi sono `12 − mese_corrente + 1` per l'anno corrente, 12 per anni futuri, 1 per anni passati.
4. **Uscite** — scadenze con `date_due` nell'anno (stato diverso da `cancelled`), fatture fornitore aperte, totale uscite. La fase 4b isola l'IVA in reverse charge (fatture integrate, imposta dell'anno, residuo da versare, cumulato beni intra-UE): è un **dettaglio** delle scadenze già conteggiate, non va sommato alle uscite.
4c. **Contributi** — versati nell'anno, imposta col criterio per cassa e differenza rispetto al maturato. Calcolati **sempre entrambi**, a prescindere dalla configurazione: servono a confrontare, non a scegliere.
5. **Liquidità** — saldo banca/cassa, saldo del conto salvadanaio, copertura mancante misurata sul conto dedicato se configurato (altrimenti sulla liquidità complessiva), saldo previsto a fine anno.
6. **Soglie** — progressione e allarmi su 85.000 € (costante `FORFETTARIO_THRESHOLD`), sia sul consuntivo sia sulla previsione.
7. **Aliquota agevolata** — `_l10n_it_forfettario_startup_info`: ultimo anno al 5%, ultimo anno in corso, agevolazione scaduta con aliquota non aggiornata.
8. **Requisiti di permanenza** — scheda dell'anno (o sua assenza), importi e superamento dei limiti.

> Le scadenze sono filtrate per **data di scadenza**, non per anno di competenza: la dashboard ragiona in termini di cassa dell'anno selezionato.

La fase 2 non interroga più direttamente i lavori previsti: usa `_l10n_it_forfettario_forecast_revenue`, condiviso con il simulatore.

### 8.3 Azioni

| Metodo | Effetto |
|---|---|
| `action_refresh()` | Invalida la cache e riapre la dashboard sullo stesso record |
| `action_generate_deadlines()` | Rigenera lo scadenziario con la base scelta **e** le scadenze IVA in reverse charge, poi apre l'elenco |
| `action_open_reverse_charge_bills()` | Elenco delle fatture estere integrate nell'anno |
| `action_set_aside()` | Wizard di accantonamento precompilato con `monthly_set_aside`; `UserError` se il registro salvadanaio non è configurato |
| `action_open_cash_flow()` | Grafico e pivot dell'andamento, filtrati su azienda e anno |
| `action_open_annual_report()` | Wizard di stampa del quadro fiscale annuale |
| `action_open_deadlines()` | Elenco / calendario delle scadenze della società |
| `action_open_expected_revenues()` | Elenco dei lavori da fatturare |
| `action_open_simulator()` | Crea un record simulatore precompilato e lo apre in dialogo |
| `action_open_requirements()` | Apre la scheda requisiti dell'anno, creandola se assente |

---

## 9. Viste, action e menu

| XML ID | Tipo | Note |
|---|---|---|
| `view_l10n_it_forfettario_dashboard_form` | form | Header con azioni, due gruppi sintetici, notebook Entrate / Uscite |
| `action_l10n_it_forfettario_dashboard` | act_window | `target: current` (pagina intera, non più popup) |
| `view_l10n_it_forfettario_tax_deadline_list` / `_form` / `_calendar` / `_search` | viste | Decorazioni per scadute, pagate, annullate |
| `action_l10n_it_forfettario_tax_deadline` | act_window | `list,form,calendar`, filtro predefinito *Da Pagare* |
| `view_l10n_it_forfettario_expected_revenue_list` / `_form` / `_search` | viste | — |
| `action_l10n_it_forfettario_expected_revenue` | act_window | `list,form`, filtro predefinito *Da Fatturare* |
| `view_l10n_it_forfettario_requirements_form` / `_list` | viste | Alert sui limiti superati |
| `action_l10n_it_forfettario_requirements` | act_window | `list,form` |
| `view_l10n_it_forfettario_simulator_form` | form | Wizard in dialogo, con avvisi sulle soglie |
| `action_l10n_it_forfettario_simulator` | act_window | `target: new` |
| `view_l10n_it_forfettario_set_aside_form` | form | Wizard di accantonamento, in dialogo |
| `view_l10n_it_forfettario_deadline_payment_form` | form | Wizard di abbinamento versamento, in dialogo |
| `view_l10n_it_forfettario_integration_doc_list` / `_form` / `_search` | viste | Documenti di integrazione |
| `action_report_forfettario_integration` | ir.actions.report | `qweb-pdf`, con binding sul modello (stampa dal menu Azioni) |
| `view_l10n_it_forfettario_cash_flow_graph_cumulative` | graph | Linea del cumulato verso gli 85.000 € |
| `view_l10n_it_forfettario_cash_flow_graph` / `_pivot` / `_list` / `_search` | viste | Vista SQL in sola lettura, elenco con `create/edit/delete = false` |
| `action_l10n_it_forfettario_cash_flow` | act_window | `graph,pivot,list`, filtri predefiniti anno corrente e raggruppamento per tipo |
| `view_l10n_it_forfettario_annual_report_form` | form | Wizard di stampa, in dialogo |
| `action_report_forfettario_annual` | ir.actions.report | `qweb-pdf`, template `report_annual_document` |
| `view_l10n_it_forfettario_inps_year_list` / `action_l10n_it_forfettario_inps_year` | list + act_window | Parametri INPS per anno, lista modificabile in riga; menu `menu_l10n_it_forfettario_inps_year` |
| `view_l10n_it_forfettario_guide_form` | form | Guida integrata: notebook di sole istruzioni e pulsanti verso le schermate |
| `action_l10n_it_forfettario_guide` | act_window | `target: current`; menu `menu_l10n_it_forfettario_guide`, ultimo della sezione |
| `menu_l10n_it_forfettario_root` | menuitem | Fatturazione → Forfettario |
| `menu_l10n_it_forfettario_dashboard_reports` | menuitem | Scorciatoia in Rendicontazione |

Le viste seguono la sintassi Odoo 17+: tag `<list>`, attributi `invisible` / `readonly` con espressioni Python dirette (nessun `attrs`), `column_invisible` per i campi usati solo dalle decorazioni.

Sul form fattura il banner di soglia è un campo `Html` (`l10n_it_forfettario_threshold_alert`): evita di ripetere lo stesso campo in due `div` con classi diverse, cosa che Odoo segnala come campo duplicato nella vista.

Il form delle scadenze monta `<chatter/>` (sintassi Odoo 17.4+), la lista mostra `activity_ids` con `widget="list_activity"`.

---

## 10. Sicurezza

`security/security.xml` definisce le regole di record multi-azienda (`company_id in company_ids`) su `tax.deadline`, `expected.revenue`, `inps.year`, `cash.flow`, `f24`, `requirements` e `integration.doc`. I wizard che scrivono con `sudo()` (`salvadanaio.setup`, `deadline.payment`, `f24._claim_attachments`) verificano prima azienda, registro e proprietario del file; i CSV del pacchetto annuale neutralizzano le celle che un foglio di calcolo leggerebbe come formule; l'import dei movimenti rifiuta file oltre 5 MB o 20.000 righe. `tax.deadline` ha inoltre un `@api.ondelete` che vieta di eliminare scadenze pagate o con versamenti. `legal.interest` è in lettura per il gruppo Fatturazione e in scrittura per i responsabili; `statement.import` e `salvadanaio.setup` sono riservati ai responsabili.

| Modello | `account.group_account_user` | `account.group_account_manager` | `account.group_account_invoice` |
|---|---|---|---|
| `dashboard` | CRUD | CRUD | — |
| `tax.deadline` | CRUD | CRUD | — |
| `expected.revenue` | CRUD | CRUD | CRUD |
| `requirements` | CRUD | CRUD | — |
| `simulator` | CRUD | CRUD | — |
| `set.aside` | CRUD | CRUD | — |
| `deadline.payment` | CRUD | CRUD | — |
| `integration.doc` | CRUD | CRUD | — |
| `annual.report` | CRUD | CRUD | — |
| `cash.flow` | sola lettura | sola lettura | — |
| `inps.year` | CRUD | CRUD | — |
| `guide` | — | — | CRUD |

La guida è aperta al gruppo Fatturazione, da cui gli altri due gruppi ereditano: chiunque veda il menu la può leggere. I lavori previsti sono accessibili anche al gruppo Fatturazione perché rappresentano attività commerciale, non contabile. `cash.flow` è una vista SQL: scrittura, creazione ed eliminazione sono negate a livello di ACL oltre che di database.

---

## 11. Installazione e aggiornamento

```bash
# installazione
odoo-bin -d <database> -i l10n_it_forfettario --stop-after-init

# aggiornamento (obbligatorio dopo modifiche a viste, security o campi)
odoo-bin -d <database> -u l10n_it_forfettario --stop-after-init
```

Nessuna versione richiede finora script di migrazione: i nuovi campi su `res.company` prendono i valori di default e i nuovi modelli partono vuoti. L'elenco completo delle modifiche per versione sta in [CHANGELOG.md](../CHANGELOG.md).

---

## 12. Test automatici

```bash
# tutta la suite del modulo
odoo-bin -d <database> -i l10n_it_forfettario --test-enable --test-tags /l10n_it_forfettario --stop-after-init

# un solo file
odoo-bin -d <database> -u l10n_it_forfettario --test-enable \
    --test-tags /l10n_it_forfettario:TestCashBasis --stop-after-init
```

218 test nel modulo base, 10 nel modulo companion. Tutti `@tagged('post_install', '-at_install')`: girano a modulo installato, quando i dati XML esistono già.

**Struttura.** `tests/common.py` definisce `ForfettarioCommon`, che estende `AccountTestInvoicingCommon` di `account` (piano dei conti, registri, partner e prodotti di prova già pronti) e configura una società forfettaria con **parametri deliberatamente rotondi**: coefficiente ATECO 100%, INPS 10%, imposta 15%. Così ogni assert è verificabile a mente — 10.000 € di incassi fanno 1.000 di INPS, 1.350 di imposta, 7.650 di netto — e un test che fallisce dice subito *quale* passaggio ha sbagliato.

Due helper condivisi: `_create_invoice()` crea documenti senza far girare gli onchange (per i test di calcolo) e `_pay()` registra e **riconcilia** un incasso tramite `account.payment.register`, che è ciò su cui poggia il criterio di cassa reale.

**Cosa copre.**

| File | Area |
|---|---|
| `test_compute_taxes.py` | Formula fiscale: gestione separata, minimale, riduzione 35%, aliquota 5%, deduzione esplicita, casi limite (imponibile negativo, fatturato nullo) |
| `test_cash_basis.py` | Cassa reale: fattura di dicembre incassata a gennaio, incassi parziali pro quota, note di credito, confronto fra i due criteri |
| `test_account_move.py` | Bollo sopra e sotto soglia, rivalsa 4%, **ordine rivalsa-bollo**, compenso imponibile, dicitura di legge, guardia sulle soglie (che avvisa e non blocca) |
| `test_reverse_charge.py` | Classificazione UE / extra-UE, servizi flaggati e beni no, scadenze mensili al 16, **indipendenza dei due generatori**, soglia beni intra-UE |
| `test_tax_deadline.py` | Saldi e acconti, soglie 51,65 / 257,52 €, rate dei commercianti, metodo previsionale, **garanzie di rigenerazione**, promemoria senza duplicati |
| `test_expected_revenue.py` | Ponderazione, anno dall'incasso previsto, creazione fattura, uscita dalle previsioni |
| `test_dashboard.py` | Indicatori, copertura sul conto dedicato, doppio criterio di deduzione, giroconto in bozza, simulatore, requisiti, aliquota agevolata |
| `test_reporting.py` | Vista SQL `cash.flow` (segni, bollo escluso, annullate escluse) e quadro fiscale annuale, template QWeb compreso |
| `test_batch4.py` | Aliquote per riga e aliquote miste, cumulato verso la soglia, abbinamento dei versamenti, documenti TD17/TD18/TD19 |
| `test_deadline_tools.py` | Ravvedimento (sanzione per fascia di ritardo, interessi legali per anno, esclusione INPS), rateazione, scadenze trimestrali del bollo e loro rigenerazione |
| `test_extras.py` | Prospetto LM/RR, pacchetto zip, simulatore inverso, accantonamento per fattura, avviso ritenuta, abbinamento degli addebiti F24 a gruppi di scadenze |

| `test_daily_tools.py` | Giorni lavorativi e festività, tasso legale da tabella, avvisi di configurazione, regola multi-azienda, divieto di eliminare scadenze pagate, F24 registrato sul conto, calendario dei versamenti, promemoria all'incasso, importazione dei movimenti (CSV, Excel, doppioni) |

**Invarianti sotto test.** Sono i comportamenti che una modifica sbadata romperebbe in silenzio:

* la rigenerazione non tocca scadenze pagate, manuali o annullate;
* i generatori di imposte e IVA non si cancellano a vicenda;
* la rivalsa si applica **prima** del bollo;
* il cron dei promemoria eseguito due volte non duplica le attività;
* un lavoro previsto fatturato esce dalle previsioni;
* il giroconto di accantonamento resta in bozza;
* l'imposta di documento è la somma delle righe, anche ad aliquote miste;
* un movimento bancario già usato non viene riproposto per un'altra scadenza;
* il progressivo verso la soglia riparte a ogni anno d'imposta;
* una scadenza pagata non si elimina;
* importare due volte lo stesso estratto non crea doppioni, e un movimento già registrato a mano non viene reimportato;
* il controllo dell'importazione non scrive nulla.

**Quando si aggiunge codice**: un test per il caso nominale e uno per il caso limite che ci ha fatto scrivere quel codice. I test che descrivono un invariante vanno accompagnati da un messaggio di assert che spieghi *perché* è un invariante, non cosa fa la riga.

---

## 12bis. Verifiche manuali

Da shell Odoo (`odoo-bin shell -d <database>`):

```python
company = env.company
year = 2026

# motore di calcolo
company._l10n_it_forfettario_compute_taxes(30000.0)

# raccolta dati
company._l10n_it_forfettario_cashed_revenue(year)
company._l10n_it_forfettario_open_invoiced(year)
company._l10n_it_forfettario_liquidity()

# generazione scadenze
deadlines = env['l10n_it_forfettario.tax.deadline']._generate_for_year(company, year)
deadlines.mapped(lambda d: (d.date_due, d.tax_type, d.amount))

# dashboard
dash = env['l10n_it_forfettario.dashboard'].create({'year': year})
dash.read(['total_revenue', 'revenue_forecast_total', 'salvadanaio_forecast',
           'deadline_open', 'salvadanaio_gap'])

# simulatore
sim = env['l10n_it_forfettario.simulator'].create({'year': year, 'extra_revenue': 8000.0})
sim.read(['simulated_taxes', 'delta_taxes', 'effective_rate', 'threshold_left'])

# cassa reale: quanto è stato incassato per fattura
company._l10n_it_forfettario_cashed_amounts(year)
company._l10n_it_forfettario_cashed_revenue_by_payment(year)

# acconti col metodo previsionale
env['l10n_it_forfettario.tax.deadline']._generate_for_year(
    company, year, acconto_revenue=12000.0)

# quadro annuale (dati, senza generare il PDF)
env['l10n_it_forfettario.annual.report'].create({'year': year})._get_report_data()

# promemoria (esegue subito il cron)
env['l10n_it_forfettario.tax.deadline']._cron_deadline_reminder()
```

I test automatici coprono i controlli elencati qui sotto; questa lista resta per le verifiche a mano su un'istanza reale, dove si vede anche l'interfaccia:

1. Rigenerare le scadenze due volte di seguito: il numero di record aperti non deve cambiare e le scadenze pagate devono sopravvivere.
2. Fattura sopra e sotto 77,47 €: la riga bollo compare e sparisce.
3. Nota di credito: il compenso forfettario deve risultare negativo.
4. Lavoro previsto fatturato: deve uscire dalle entrate previste senza doppio conteggio.
5. Flag rivalsa attivo su Gestione Separata, fattura da 1.000 € → riga rivalsa da 40 €, compenso forfettario 1.040 €; disattivando il flag la riga sparisce.
6. Cron eseguito due volte nello stesso giorno: nessuna attività duplicata sulla stessa scadenza.
7. Fattura che porta il cumulato oltre 85.000 € → banner rosso e popup; spostandola sotto soglia entrambi spariscono.
8. Fattura fornitore estero di servizi da 100 € registrata a marzo → *IVA da Versare* 22 € e scadenza "IVA Reverse Charge marzo" al 16 aprile.
9. `_generate_for_year` e `_generate_reverse_charge` eseguiti in qualsiasi ordine: nessuno dei due cancella le scadenze dell'altro.
10. Fattura in valuta estera: l'imponibile da integrare deve risultare convertito al cambio della data documento.
11. Fattura del 20/12 incassata il 10/01 → conteggiata nell'anno successivo col criterio per incasso, nell'anno di emissione con quello per data documento.
12. Incasso parziale del 40% di una fattura → concorre al reddito il 40% del compenso, non l'intero né zero.
13. Rigenerazione con `acconto_revenue=None` → importi identici alla versione precedente: il metodo storico non deve essere cambiato.
14. Accantonamento: il giroconto creato resta in **bozza** e ha due righe di pari importo su conti diversi.
15. Vista `cash.flow`: la somma dei movimenti `invoice` di un anno coincide con il fatturato emesso della dashboard, bollo escluso.
16. Fattura estera con due righe a 22% e 10% → l'imposta di documento è la somma delle due, non il totale per un'aliquota media.
17. Scadenza pagata con un movimento bancario → il movimento non compare più fra i candidati di un'altra scadenza.
18. Documento di integrazione su acquisto di beni intra-UE → tipo TD18; su servizi → TD17.

---

## 13. Punti di estensione

| Necessità | Dove intervenire |
|---|---|
| Cassa professionale diversa da INPS | Override di `_l10n_it_forfettario_compute_taxes` con nuovo valore in `l10n_it_forfettario_inps_type` |
| Nuove scadenze (es. INAIL, tributi locali) | Estendere la selection `tax_type` e `_generate_for_year` |
| Date con proroghe o slittamenti festivi | Override di `_prepare_deadline_vals` per correggere `date_due` |
| Cassa effettiva su data di pagamento | Riscrivere `_l10n_it_forfettario_cashed_revenue` partendo dalle riconciliazioni (`matched_debit_ids` / `matched_credit_ids`) |
| Lavori previsti da preventivi | Modulo ponte su `sale.order` che crea record `expected.revenue` (`sale` non è dipendenza) |
| Canali di notifica diversi (email, SMS) | Estendere `_schedule_reminder` su `tax.deadline` |
| Aliquote e limiti di altre casse | Costanti in `res_company.py` più i campi di configurazione corrispondenti |
| Classificazione diversa degli acquisti esteri (es. per conto o categoria prodotto) | Override di `_compute_l10n_it_forfettario_reverse_charge` su `account.move` |
| Trasmissione allo SdI del documento di integrazione | Estendere `l10n_it_forfettario.integration.doc` con la generazione XML e l'aggancio a `l10n_it_edi`. Prima di farlo, leggere §7bis.1ter: il confine è una scelta, non una dimenticanza |
| Periodicità IVA diversa dalla mensile | `_generate_reverse_charge`: raggruppare per trimestre e spostare `IVA_RC_DUE_DAY` |
| Riconoscimento automatico dei versamenti | `_find_candidate_payments()` restituisce già i candidati: aggiungere un cron che abbini quelli con importo e data esatti |
| Finestra di abbinamento diversa | Costante `MATCH_WINDOW_DAYS` in `tax_deadline.py` |
| Altre sorgenti nell'andamento (es. finanziamenti) | Aggiungere un ramo `UNION ALL` in `cash_flow.py` e una voce alla selection `flow_type` |
| Conferma automatica del giroconto di accantonamento | Override di `action_create_move` con `move.action_post()` — sconsigliato: il denaro si muove fuori da Odoo |
| Sezioni nuove nel quadro annuale | `_get_report_data()` per i dati, `report/annual_report_templates.xml` per la resa |

---

## 14. Convenzioni di sviluppo

* Formula fiscale unica su `res.company` (vedi §2).
* Costanti normative in testa ai file, mai valori magici nel corpo dei metodi.
* La rigenerazione dello scadenziario non tocca mai record pagati o manuali: garanzia da preservare in ogni modifica.
* Interfaccia e messaggi utente in italiano, codice e commenti in italiano coerentemente con l'esistente, stringhe utente sempre incapsulate in `_()`.
* Estensioni dei modelli core solo via `_inherit`, sempre con chiamata a `super()`.
* Ogni nuovo modello richiede la riga corrispondente in `security/ir.model.access.csv`.
* Mai lo stesso campo due volte nella stessa vista: se serve una resa condizionale, calcolare un campo `Html` (vedi il banner di soglia in fattura).
* Ogni modifica al comportamento va accompagnata da un test in `tests/` (§12). La suite è il contratto del modulo: se un invariante non è sotto test, prima o poi qualcuno lo rompe.

---

## 15. Modulo companion `l10n_it_forfettario_sale`

Repository separato (`../l10n_it_forfettario_sale`), dipendenze `sale` + `l10n_it_forfettario`, `auto_install = True`.

Esiste separato per una ragione sola: non trascinare `sale` nelle dipendenze del modulo base, che deve restare installabile da chi fattura senza ciclo attivo.

Estende `sale.order` con `l10n_it_forfettario_expected_revenue_id` e tre agganci:

| Metodo | Effetto |
|---|---|
| `action_confirm()` | Crea il lavoro previsto in stato *Confermato*; salta se già collegato, se la società non è in forfettario o se l'imponibile è zero |
| `_create_invoices()` | Porta il lavoro a *Fatturato* e lo collega alla fattura generata: è la garanzia contro il doppio conteggio |
| `_action_cancel()` | Annulla il lavoro, se non è già fatturato |

La data di incasso prevista è `data concordata (o oggi) + giorni del termine di pagamento`, con `DEFAULT_PAYMENT_TERM_DAYS = 30` di ripiego. La probabilità è fissata al 100%: un ordine confermato è un impegno, non un'ipotesi.

Se si aggiunge un aggancio nuovo, va mantenuto l'invariante: **un lavoro previsto collegato a un ordine non deve mai restare aperto dopo la fatturazione dell'ordine.**
