# Documentazione Funzionale — Italia · Regime Forfettario

Modulo: `l10n_it_forfettario`
Versione: 18.0.1.0.0
Destinatari: analisti funzionali, commercialisti, key user.

---

## 1. Scopo e ambito

Il modulo copre il ciclo attivo e la pianificazione fiscale di un contribuente italiano in **Regime Forfettario** (L. 190/2014, art. 1 commi 54-89) gestito su Odoo 18.

Tre aree funzionali:

| Area | Obiettivo | Oggetti coinvolti |
|---|---|---|
| Automazione fatturazione | Emettere fatture formalmente corrette senza intervento manuale | `account.move`, `account.move.line` |
| Pianificazione fiscale | Sapere in ogni momento quanto accantonare e quando pagare | `l10n_it_forfettario.dashboard`, `l10n_it_forfettario.tax.deadline` |
| Previsione entrate | Completare il quadro annuale con i lavori non ancora fatturati | `l10n_it_forfettario.expected.revenue` |
| Sorveglianza del regime | Accorgersi in tempo di soglie, requisiti e scadenza dell'aliquota agevolata | `l10n_it_forfettario.requirements`, `l10n_it_forfettario.simulator`, `account.move` |
| Acquisti esteri | Calcolare l'IVA da integrare in reverse charge e ricordarne il versamento | `account.move`, `l10n_it_forfettario.tax.deadline` |
| Analisi e rendicontazione | Vedere l'andamento dell'anno e produrre il quadro per il commercialista | `l10n_it_forfettario.cash.flow`, `l10n_it_forfettario.annual.report` |

### Non obiettivi (fuori ambito)

Il modulo **non**:

* genera né trasmette deleghe F24 (nessuna integrazione con l'Agenzia delle Entrate);
* gestisce IVA sulle vendite, liquidazioni periodiche o esterometro (il forfettario non li applica); l'unica IVA trattata è quella dovuta in reverse charge sugli acquisti esteri (§7.6-7.7), di cui produce il documento di integrazione ma **non** la trasmissione allo SdI;
* sostituisce il commercialista: tutti gli importi generati, compresi ravvedimento, rateazione e prospetto del quadro LM, sono **stime** basate sui parametri configurati. Per la dichiarazione dei redditi e per i versamenti valgono solo i dati del commercialista.

---

## 2. Glossario

| Termine | Significato nel modulo |
|---|---|
| **Compenso / fatturato** | Imponibile delle fatture attive, al netto della marca da bollo, con segno negativo per le note di credito |
| **Principio di cassa** | Il fatturato rileva nell'anno in cui è **incassato**, non in cui è fatturato |
| **Imponibile fiscale** | Fatturato × coefficiente di redditività ATECO |
| **Salvadanaio** | Somma di INPS + imposta sostitutiva stimate: la cifra da accantonare |
| **Scadenza** | Record di imposta da pagare, con data, importo e stato |
| **Anno di competenza** | Anno d'imposta cui la scadenza si riferisce (diverso dall'anno in cui si paga) |
| **Lavoro previsto** | Prestazione concordata ma non ancora fatturata, con incasso atteso |
| **Importo ponderato** | Compenso previsto × probabilità di incasso |
| **Reverse charge** | Acquisto da fornitore estero in cui l'IVA è dovuta dal committente italiano: il forfettario la versa senza poterla detrarre |

---

## 3. Configurazione fiscale

*Fatturazione → Configurazione → Impostazioni → sezione "Regime Forfettario (Italia)"*

| Parametro | Tipo | Default | Effetto |
|---|---|---|---|
| Attiva Regime Forfettario | Booleano | No | Interruttore generale: attiva bollo automatico e dicitura di legge |
| Addebita il Bollo al Cliente | Booleano | Sì | Oltre 77,47 € aggiunge la riga da 2 € in fattura; se spento il bollo viene solo dichiarato nei Dati Bollo della fattura elettronica |
| Coefficiente ATECO (%) | Decimale | 67,0 | Percentuale di redditività applicata al fatturato |
| Imposta Sostitutiva | 5% / 15% | 15% | Aliquota sull'imponibile netto contributi |
| Cassa Previdenziale INPS | Gestione Separata / Artigiani e Commercianti | Gestione Separata | Determina la formula contributiva e il calendario delle scadenze |
| Aliquota INPS (%) | Decimale | 26,07 | Percentuale sul reddito (GS) o sull'eccedenza del minimale (A&C) |
| Quota Fissa INPS (€) | Decimale | 0,00 | Contributo fisso annuo (solo A&C) |
| Minimale INPS (€) | Decimale | 18.415,00 | Soglia oltre la quale scatta la quota variabile (solo A&C) |
| Riduzione INPS 35% | Booleano | No | Applica la riduzione contributiva su quota fissa ed eccedenza (solo A&C) |
| Rivalsa INPS 4% | Booleano | No | Aggiunge in fattura la riga di rivalsa al 4% (solo GS) |
| Diritto Camerale Annuo (€) | Decimale | 0,00 | Se > 0 genera la relativa scadenza annuale |
| Data Inizio Attività | Data | vuota | Determina l'ultimo anno con aliquota agevolata al 5% |
| Primo / Secondo Promemoria Scadenze | Intero | 15 / 5 | Giorni di anticipo dei promemoria automatici. 0 disattiva |
| Reverse Charge Acquisti Esteri | Booleano | No | Attiva l'integrazione IVA sulle fatture di fornitori esteri e le relative scadenze mensili |
| Aliquota IVA Reverse Charge (%) | Decimale | 22,0 | Aliquota proposta nell'integrazione, modificabile sul singolo documento |
| Criterio di Cassa | Incasso effettivo / Data documento | Incasso effettivo | Come si determina il fatturato dell'anno (§4.5) |
| Deduzione Contributi | Maturato / Versato | Maturato | Quali contributi si deducono dall'imponibile (§4.4) |
| Conto Salvadanaio Fiscale | Registro | vuoto | Se valorizzato, la copertura delle tasse si misura su questo saldo (§8.4) |

I parametri sono **per azienda** (`res.company`): in multi-company ogni società ha la propria configurazione.

---

## 4. Regole di calcolo

### 4.1 Base imponibile

```
imponibile = fatturato_considerato × (coefficiente_ateco / 100)
```

### 4.2 Contributi INPS

**Gestione Separata** (professionisti senza cassa):

```
inps = imponibile × (aliquota_inps / 100)
```

Nessun minimale: il contributo è proporzionale al reddito.

**Artigiani e Commercianti**:

```
quota_fissa    = quota_fissa_configurata
quota_variabile = max(0, imponibile − minimale) × (aliquota_inps / 100)

se riduzione_35%:
    quota_fissa    ×= 0,65
    quota_variabile ×= 0,65

inps = quota_fissa + quota_variabile
```

### 4.3 Imposta sostitutiva

I contributi previdenziali sono deducibili dall'imponibile:

```
base_imposta = max(0, imponibile − inps)
imposta      = base_imposta × (aliquota_imposta / 100)
```

### 4.4 Risultati sintetici

```
salvadanaio = inps + imposta
netto       = fatturato_considerato − salvadanaio
```

**Quali contributi si deducono.** La norma ammette in deduzione i contributi *effettivamente versati* nell'anno; il modulo consente entrambi i criteri:

| Criterio | Cosa deduce | Quando serve |
|---|---|---|
| **Maturato** (default) | I contributi calcolati sul reddito dell'anno | Accantonamento prudenziale: stima l'imposta per difetto e quindi non fa mancare i soldi |
| **Versato** | Le sole scadenze INPS marcate come pagate con data di versamento nell'anno | Stima dichiarativa: aderente alla norma |

Il criterio si sceglie in configurazione, ma **la dashboard mostra sempre entrambi i risultati e la differenza**: sono due letture dello stesso anno, non una giusta e una sbagliata. Il criterio per cassa dipende dal fatto che le scadenze vengano marcate come pagate: se non lo si fa, la deduzione risulta nulla e l'imposta massima.

### 4.5 Determinazione del fatturato incassato

Il regime è per cassa: conta quando il denaro arriva. Il modulo offre due criteri.

| Criterio | Come funziona | Effetto |
|---|---|---|
| **Incasso effettivo** (default) | Parte dalle **riconciliazioni** con data nell'anno e attribuisce a ciascuna fattura la quota realmente riscossa | Corretto: una fattura di dicembre incassata a gennaio è reddito dell'anno successivo; gli incassi parziali pesano in proporzione |
| **Data documento** | Fatture con data documento nell'anno e stato di pagamento pagato / in pagamento | Rapido ma approssimativo: la fattura resta nell'anno di emissione |

La dashboard espone a parte, sotto il fatturato incassato, la quota che arriva da **fatture datate in anni precedenti**: è già compresa nel totale e serve a spiegare perché l'incassato differisce dal fatturato emesso nell'anno. Con il criterio per data documento è sempre zero.

Il compenso si ripartisce pro quota: se di una fattura da 1.000 € si sono incassati 400 €, concorrono al reddito 400 € di compenso, marca da bollo esclusa.

> **Cambiare criterio cambia i numeri storici.** Passando da un criterio all'altro il fatturato degli anni già chiusi si sposta. Farlo con cognizione, e non a metà dichiarazione.

---

## 5. Automazioni sul ciclo attivo

### 5.1 Marca da bollo

* Trigger: modifica delle righe fattura su fatture cliente / note di credito, con regime forfettario attivo.
* Regola: se l'imponibile **escluso il bollo stesso** supera 77,47 €, viene aggiunta una riga "Marca da Bollo" da 2,00 € con la stessa imposta delle righe di compenso (lo SdI rifiuta le righe senza natura IVA; se il compenso non ha imposte, nemmeno il bollo) e il campo *Dati Bollo* della fattura elettronica viene valorizzato a 2,00 €; se scende sotto soglia, la riga viene rimossa.
* Con *Addebita il Bollo al Cliente* spento la riga non viene creata (e viene tolta se c'era): il bollo resta a carico dell'emittente, il totale non cambia e oltre soglia viene compilato solo il campo *Dati Bollo*.
* Alla conferma, un documento oltre soglia senza *Dati Bollo* (creato senza passare dal form: import, ordini di vendita) lo riceve comunque.
* Se è installato il modulo OCA `l10n_it_account_stamp`, il bollo in fattura lo gestisce lui: questo modulo non aggiunge la riga e non scrive i *Dati Bollo*. La riga di bollo OCA resta comunque fuori dal *Compenso Forfettario*.
* Il prodotto usato è `product_product_marca_da_bollo`, creato all'installazione con `noupdate="1"` (le personalizzazioni dell'utente sopravvivono agli aggiornamenti).

### 5.2 Dicitura di legge

Alla creazione di una fattura cliente in regime forfettario, nelle note del documento viene aggiunta la dicitura obbligatoria, seguita dall'assolvimento del bollo, se non già presente. Il testo dipende dalla **data del documento** (oggi, se la bozza non ha ancora una data):

* fino al 31/12/2026: «Operazione effettuata ai sensi dell'art. 1, commi da 54 a 89, della Legge n. 190/2014 e successive modificazioni. Regime Forfettario.»
* dal 01/01/2027 (nuovi Testi Unici): «Operazione in regime forfettario, senza applicazione dell'IVA ai sensi dell'art. 234, comma 1, lett. a), del D.Lgs. 117/2026 e dell'art. 157 del D.Lgs. 10/2026. Compenso non soggetto a ritenuta d'acconto ai sensi dell'art. 235, comma 4, del D.Lgs. 117/2026.»

Alla conferma la dicitura viene riallineata alla data definitiva: una bozza creata a dicembre 2026 e datata gennaio 2027 esce con il testo nuovo, e viceversa. Un testo riscritto a mano non viene toccato.

Lo stesso criterio vale per il documento di integrazione delle fatture estere: dal 2027 richiama l'art. 64 del D.Lgs. 10/2026 al posto dell'art. 17, comma 2, del D.P.R. 633/1972.

### 5.3 Rivalsa INPS 4%

* Attiva solo con flag *Rivalsa INPS 4%* e cassa *Gestione Separata*.
* Trigger: modifica delle righe su fatture cliente / note di credito.
* Regola: riga "Rivalsa INPS 4% (Gestione Separata)" pari al 4% dell'imponibile escluse la rivalsa stessa e la marca da bollo. L'importo si ricalcola a ogni modifica; disattivando il flag la riga viene rimossa.
* **La rivalsa concorre al reddito imponibile** del forfettario: a differenza del bollo resta dentro il *Compenso Forfettario* e quindi dentro tutti i calcoli fiscali.
* Ordine di applicazione: prima la rivalsa, poi la marca da bollo, che si misura sul totale del documento comprensivo di rivalsa.

### 5.4 Esclusione del bollo dal fatturato

La marca da bollo è un'anticipazione, non un compenso: viene **esclusa** da tutti i calcoli fiscali del modulo (campo `Compenso Forfettario` su ogni fattura).

### 5.5 Guardia sulle soglie in fattura

Il controllo delle soglie non aspetta la dashboard: gira su ogni fattura cliente, anche in bozza, confrontando il fatturato dell'anno (tutte le fatture registrate, incassate o no) con questo documento incluso.

| Stato | Condizione | Comportamento |
|---|---|---|
| Sotto controllo | Cumulato < 76.500 € (90% della soglia) | Nessun avviso |
| In avvicinamento | Cumulato ≥ 76.500 € | Banner giallo con il margine residuo |
| Soglia 85.000 € superata | Cumulato ≥ 85.000 € | Banner rosso + popup di avvertimento |
| Soglia 100.000 € superata | Cumulato ≥ 100.000 € | Banner rosso: uscita immediata dal regime |

L'avviso non blocca mai l'emissione: la decisione resta dell'utente, che però la prende con il dato davanti.

---

### 5.6 Promemoria di accantonamento all'incasso

Quando una fattura di vendita passa a pagata, e l'azienda ha un conto salvadanaio e l'opzione *Promemoria di Accantonamento* attiva, sulla fattura nasce un'attività con la quota da accantonare (compenso × aliquota effettiva dell'anno). Una sola attività per fattura.

## 6. Lavori da Fatturare (entrate previste)

*Fatturazione → Forfettario → Lavori da Fatturare*

Registro delle prestazioni concordate ma non ancora fatturate.

### 6.1 Dati gestiti

| Campo | Note funzionali |
|---|---|
| Descrizione lavoro | Obbligatoria, identifica la prestazione |
| Cliente | Facoltativo in bozza, obbligatorio per creare la fattura |
| Compenso previsto | Imponibile atteso, al netto di bolli e rivalse |
| Probabilità (%) | 0-100. Genera l'importo ponderato usato nelle previsioni |
| Fatturazione prevista | Data in cui si prevede di emettere la fattura |
| Giorni di pagamento | Propone la data di incasso a partire dalla data di fatturazione |
| Incasso previsto | **Determina l'anno d'imposta** del lavoro (principio di cassa) |

### 6.2 Ciclo di vita

```
Bozza ──Conferma──► Confermato ──Crea Fattura──► Fatturato
  │                      │
  └──────Annulla─────────┴──► Annullato
```

* **Bozza**: trattativa o stima, già conteggiata nelle previsioni.
* **Confermato**: lavoro acquisito.
* **Fatturato**: la fattura esiste; il lavoro **esce** dalle entrate previste ed entra nel fatturato reale (emesso o incassato) — nessun doppio conteggio.
* **Annullato**: escluso da ogni calcolo.

Sono considerati nelle previsioni solo i lavori in stato *Bozza* o *Confermato* con incasso previsto nell'anno analizzato.

### 6.3 Creazione fattura

Il pulsante *Crea Fattura* genera una fattura cliente **in bozza** con una riga pari al compenso previsto e data documento uguale alla fatturazione prevista. Il lavoro passa a *Fatturato* e resta collegato alla fattura. Le automazioni standard (bollo, dicitura) si applicano normalmente alla fattura creata.

---

## 7. Scadenziario Tasse

*Fatturazione → Forfettario → Scadenziario Tasse*

### 7.1 Tipi di scadenza gestiti

| Tipo | Quando |
|---|---|
| Saldo Imposta Sostitutiva | 30/06 dell'anno successivo alla competenza |
| Primo Acconto Imposta Sostitutiva | 30/06 dell'anno successivo (50%, oppure 40%) |
| Secondo Acconto Imposta Sostitutiva | 30/11 dell'anno successivo (50%, oppure 60%; 100% se rata unica) |
| Saldo INPS | 30/06 dell'anno successivo |
| Primo / Secondo Acconto INPS | 30/06 e 30/11 dell'anno successivo (50% dell'acconto ciascuno) |
| Rata Fissa INPS | 16/05, 20/08, 16/11 dell'anno di competenza e 16/02 dell'anno seguente |
| Diritto Camerale | 30/06 dell'anno successivo |
| IVA Reverse Charge Acquisti Esteri | 16 del mese successivo a quello di registrazione delle fatture |
| Altro | Inserimento manuale libero |

### 7.2 Regole di generazione automatica

Base di calcolo: fatturato scelto nella dashboard (solo incassato oppure incassato + previsioni).

**Imposta sostitutiva** (imposta stimata = `I`):

* Saldo pari a `I` **meno gli acconti dell'anno** (vedi sotto), generato solo se resta qualcosa da versare.
* Acconti: nessuno se `I < 51,65 €`; unica rata al 30/11 pari a `I` se `51,65 ≤ I < 257,52 €`; altrimenti due rate, al 30/06 e al 30/11, divise secondo l'impostazione *Ripartizione Acconti d'Imposta*: 50% e 50% (default, regola dei soggetti ISA e forfettari, art. 58 DL 124/2019) oppure 40% e 60%. Il totale è lo stesso.

**INPS Gestione Separata** (contributo stimato = `C`):

* Saldo pari a `C` meno gli acconti dell'anno, al 30/06.
* Acconto complessivo `0,80 × C`, diviso in due rate uguali (30/06 e 30/11).

**INPS Artigiani e Commercianti**:

* Quota fissa: quattro rate uguali (16/05, 20/08, 16/11, 16/02 dell'anno seguente).
* Quota variabile sull'eccedenza del minimale: saldo al 30/06 (al netto degli acconti dell'anno) + acconto pari al **100%** della variabile, in due rate uguali (30/06 e 30/11). L'acconto si calcola sul reddito dell'anno di competenza con minimale e aliquota **dell'anno successivo**.

**Saldo al netto degli acconti.** Gli acconti per l'anno `N` sono le scadenze di acconto registrate sull'anno di competenza `N − 1`, generate dal modulo o inserite a mano. Per quelle pagate vale l'importo versato (un acconto ricalcolato al ribasso lascia più saldo), per quelle aperte l'importo dovuto; le annullate non contano. Se gli acconti superano il dovuto, il saldo non viene generato e il **credito** riduce gli acconti dell'anno dopo, a partire dal primo: la nota della scadenza lo dichiara. Chi inizia a usare il modulo a metà storia inserisce a mano gli acconti dell'anno precedente, altrimenti il primo saldo risulta pari all'intera imposta.

**Parametri INPS per anno.** Aliquota, quota fissa e minimale cambiano ogni anno. In *Forfettario → Configurazione → Parametri INPS per Anno* si registra una riga per anno; gli anni senza riga usano i valori delle Impostazioni. Dashboard, simulatore, quadro annuale e scadenziario calcolano ogni anno con i suoi parametri.

**Diritto camerale**: importo configurato, scadenza 30/06 dell'anno successivo, generato solo se > 0.

**Metodo di calcolo degli acconti.** Il saldo si calcola sempre sul consuntivo dell'anno di competenza; per gli **acconti** si sceglie fra due basi:

| Metodo | Base degli acconti | Quando conviene |
|---|---|---|
| **Storico** (default) | L'imposta dell'anno di competenza | Redditi stabili o in crescita |
| **Previsionale** | La stima delle entrate dell'anno successivo, ricavata dalle fatture e dai lavori con incasso previsto in quell'anno | Fatturato in calo: evita di anticipare soldi su redditi che non si faranno |

> Il metodo previsionale è legittimo, ma **versare meno del dovuto comporta sanzioni**. Ogni scadenza generata in previsionale riporta la base usata nelle proprie note, e la dashboard avvisa quando il metodo è attivo.

**Imposta di bollo sulle fatture elettroniche**: somma dei bolli dichiarati (`l10n_it_stamp_duty`) nelle fatture confermate, per trimestre di data documento. Scadenze 31/05, 30/09, 30/11 e ultimo giorno di febbraio dell'anno dopo; se il primo trimestre non supera 5.000 € si versa col secondo, se i primi due non li superano si versano col terzo (art. 6 DM 17/6/2014).

**Data effettiva.** Ogni scadenza generata è posta al primo giorno lavorativo utile: sabato, domenica e festività nazionali (lunedì dell'Angelo compreso) fanno slittare il termine; i versamenti con termine dal 1° al 20 agosto sono al 20 agosto. Le festività locali non sono considerate.

### 7.2bis Rateazione di saldo e primo acconto

Da 2 a 7 rate: la prima alla scadenza, le successive il 16 di ogni mese (20 agosto), l'ultima entro il 16 dicembre. Interesse 4% annuo con anno commerciale (art. 20 D.Lgs. 241/1997): frazione di mese fino al primo 16, poi 0,33% al mese (0,18% – 0,51% – 0,84% – 1,17% – 1,50% – 1,83% partendo dal 30/06). Ogni scadenza scelta diventa n scadenze dello stesso tipo, in quote uguali; gli interessi di ciascuna rata sono una scadenza di tipo *Interessi di Rateazione*. Ammessi solo saldo e primo acconto (imposta e INPS), interamente da pagare e con la stessa data.

### 7.2ter Ravvedimento operoso

Sanzione ridotta in percentuale dell'imposta versata in ritardo (art. 13 D.Lgs. 472/1997), su sanzione base 25% (12,5% entro 90 giorni) per le scadenze dal 1/9/2024 e 30% (15%) per le precedenti:

| Ritardo | Riduzione | Dal 1/9/2024 | Prima |
|---|---|---|---|
| fino a 14 giorni | 1/10 della sanzione giornaliera | 0,0833% al giorno | 0,1% al giorno |
| 15–30 giorni | 1/10 | 1,25% | 1,5% |
| 31–90 giorni | 1/9 | 1,39% | 1,67% |
| entro il 31/10 dell'anno successivo | 1/8 | 3,125% | 3,75% |
| oltre | 1/7 | 3,57% | 4,29% (poi 5%) |

Interessi legali giorno per giorno al tasso di ciascun anno (2023 5%, 2024 2,5%, 2025 2%, 2026 1,6%; un anno non in tabella usa l'ultimo noto). Il termine di partenza è la scadenza spostata al lunedì se cade nel fine settimana. Non si applica alle scadenze INPS. Codici tributo proposti: 1792 saldo, 1790 primo acconto, 1791 secondo acconto, 8913 sanzione, 1992 interessi.

Il tasso legale di ogni anno sta nella tabella *Tassi di Interesse Legale*, modificabile dall'utente; un anno senza riga usa l'ultimo tasso noto e genera un avviso in dashboard.

### 7.2quater Abbinamento con l'estratto conto

Per ogni addebito incollato (data, importo, descrizione) si cercano le scadenze aperte con data fra 400 giorni prima e 45 dopo l'addebito; fra le 18 più vicine si prova prima la singola, poi i gruppi fino a 6, e si prende il gruppo la cui somma dei residui coincide al centesimo (a parità di numero, quello più vicino alla data). Una scadenza si abbina a un solo addebito.

### 7.2quinquies Importazione dei movimenti bancari

La procedura legge un file Excel (`.xlsx`, `.xls`) o CSV esportato dalla banca. Trova la riga delle intestazioni cercando una colonna data e l'importo (colonna unica, oppure accrediti e addebiti), ignora le righe senza data o a importo zero e propone un controllo prima di scrivere.

Un movimento è considerato già presente, e quindi saltato, se sul conto esiste lo stesso movimento importato (stessa data, importo e descrizione) oppure una registrazione manuale dello stesso importo entro 5 giorni: giroconti verso il salvadanaio e F24 registrati dallo scadenziario. Ogni registrazione ne assorbe una sola.

I movimenti importati entrano nel registro di banca con contropartita sul conto transitorio: la procedura non riconcilia fatture né pagamenti.

### 7.3 Rigenerazione: cosa viene toccato

| Scadenza | Rigenerando... |
|---|---|
| Generata automaticamente, stato Bozza o Da pagare | **Eliminata e ricreata** con i nuovi importi |
| Generata automaticamente, stato Pagata | **Conservata** |
| Inserita manualmente (qualsiasi stato) | **Conservata** |
| Annullata | **Conservata** |

Una scadenza conservata **occupa il suo posto**: per lo stesso anno e tipo la stima non viene ricreata (per le rate fisse INPS si ricreano solo quelle mancanti, dalle ultime in ordine di data).

Questo consente di rigenerare le stime ogni volta che il fatturato cambia, senza perdere lo storico dei versamenti.

### 7.4 Ciclo di vita di una scadenza

```
Bozza ──Conferma──► Da Pagare ──Segna come Pagata──► Pagata
   ▲                    │
   └──Riporta a Bozza───┤
                        └──Annulla──► Annullata
```

Una scadenza è **Scaduta** quando è in stato *Da Pagare* e la data di scadenza è precedente a oggi. È una condizione calcolata, non uno stato: si aggiorna da sola senza operazioni pianificate.

Il campo *Importo Versato* consente versamenti parziali: il *Residuo* è la differenza rispetto al dovuto.

**Registrare un versamento da un movimento bancario.** Il pulsante *Registra Versamento* sulla scadenza propone le uscite di banca o cassa compatibili — importo in uscita, data entro 45 giorni dalla scadenza, movimento non già collegato a un'altra scadenza — e le abbina con un clic, riportando importo, data e riferimento. Coprendo l'intero dovuto la scadenza si chiude; altrimenti resta aperta per il residuo.

Il modulo non genera il pagamento: riconosce quello già registrato. Un F24 non può pagare due scadenze.

**Versamento con registrazione contabile.** *Registra Versamento*, se non si sceglie un movimento bancario già presente, può scrivere l'uscita: dare al conto imposte e contributi, avere al conto di banca scelto, registrazione confermata. Il conto di contropartita è ricordato sull'azienda. *Segna come Pagata* non crea registrazioni.

**Eliminazione.** Una scadenza con versamenti registrati non si elimina: si riporta in bozza o si annulla.

**Archivio F24.** Un F24 versato è un documento a sé (data, importo, riferimento, file allegati) collegato alle scadenze che copre; mostra la differenza fra importo versato e totale delle scadenze. Non genera pagamenti né cambia lo stato delle scadenze. Il pacchetto zip annuale include, nella cartella `F24`, i file degli F24 con data di versamento nell'anno, di quelli collegati ai versamenti dell'anno e gli allegati delle scadenze versate.

### 7.5 Promemoria automatici

Un'operazione pianificata giornaliera crea un'**attività** sul responsabile della scadenza:

| Momento | Condizione |
|---|---|
| Primo avviso | Mancano N giorni (default 15) |
| Secondo avviso | Mancano N giorni (default 5) |
| Avviso di ritardo | Scadenza superata e ancora da pagare |

* I giorni di preavviso sono configurabili per azienda; il valore 0 disattiva il relativo avviso.
* Ogni avviso parte una sola volta: i flag *Promemoria Inviato* impediscono i duplicati.
* Spostare la data di scadenza o riaprire una scadenza azzera i flag, così il ciclo di avvisi riparte sulla nuova data.
* Le scadenze hanno anche un registro conversazioni: variazioni di importo, data e stato restano tracciate.

### 7.6 IVA in reverse charge sugli acquisti esteri

Il forfettario non applica IVA sulle proprie vendite, ma **quando acquista da un fornitore estero diventa debitore d'imposta in Italia**: deve integrare la fattura, versare l'IVA con F24 entro il **16 del mese successivo** alla registrazione e non può portarla in detrazione. È un costo pieno.

La funzione si attiva con il parametro *Reverse Charge Acquisti Esteri* nelle impostazioni.

**Come viene classificata una fattura fornitore**

| Campo | Origine | Note |
|---|---|---|
| Area Fornitore | Paese del fornitore confrontato con quello dell'azienda | *Italia* / *Unione Europea* / *Extra-UE*. Senza paese sul contatto resta *Italia* |
| Oggetto dell'Acquisto | Proposto *Servizi*, modificabile | Distingue i servizi (art. 7-ter) dai beni |
| Soggetta a Reverse Charge | Proposto in automatico, modificabile | Determina se l'IVA entra nella scadenza mensile |
| Aliquota IVA da Integrare | Dalle impostazioni (default 22%) | Modificabile per operazioni ad aliquota ridotta |
| Imponibile da Integrare | Imponibile del documento convertito in valuta aziendale | Segno negativo per le note di credito |
| IVA da Versare | Somma dell'imposta calcolata **riga per riga** | Zero se il flag è disattivo |

**Aliquote per riga.** L'aliquota indicata sul documento è una proposta che scende su tutte le righe; una singola riga può averne una diversa (aliquote ridotte, documenti misti). L'imposta totale è la somma dei calcoli di riga, non il prodotto di totale per aliquota: arrotondare sul totale darebbe un risultato diverso da quello esposto dal fornitore. Quando le righe non hanno tutte la stessa aliquota, la fattura lo segnala.

**Proposta automatica del flag.** Si attiva solo sui **servizi** da fornitori UE ed extra-UE, sempre rilevanti in Italia. I beni restano esclusi per difetto, perché le regole divergono:

* **beni intra-UE**: sotto i 10.000 € annui di acquisti l'imposta resta al paese di origine (il fornitore addebita la propria IVA); superata la soglia — o esercitando l'opzione — l'operazione va assoggettata in Italia;
* **beni extra-UE**: l'imposta si assolve in dogana con la bolletta doganale, non con l'integrazione.

In entrambi i casi il flag è modificabile a mano: il paese del fornitore da solo non basta a decidere. Il cumulato annuo degli acquisti intra-UE di beni è comunque tracciato e la dashboard avvisa al superamento dei 10.000 €.

**Generazione delle scadenze.** Una scadenza per **mese di registrazione**, con importo pari alla somma dell'IVA integrata delle fatture di quel mese e data di versamento al 16 del mese successivo (le fatture di dicembre scadono il 16 gennaio). Ogni scadenza elenca le fatture che la compongono, e ogni fattura riporta la scadenza in cui è confluita.

Le scadenze IVA hanno un generatore separato da quello di imposte e contributi: la rigenerazione dello scadenziario fiscale **non le tocca**, e viceversa. Valgono le stesse garanzie del §7.3 — si eliminano solo le scadenze automatiche ancora aperte. Un'operazione pianificata giornaliera le tiene allineate man mano che si registrano fatture estere; a gennaio riallinea anche l'anno precedente, per le fatture di dicembre registrate in ritardo.

### 7.7 Documento di integrazione (TD17 / TD18 / TD19)

Dalla fattura estera registrata si genera il **documento di integrazione**, che riporta i dati da inserire nell'integrazione elettronica.

| Tipo | Quando |
|---|---|
| **TD17** | Acquisto di servizi da soggetto estero, UE o extra-UE (art. 7-ter) |
| **TD18** | Acquisto di beni intracomunitari |
| **TD19** | Acquisto di beni già presenti in Italia da soggetto estero (art. 17 c. 2) |

Il tipo è proposto in base a natura dell'acquisto e area del fornitore, e resta modificabile. Ogni fattura può avere **un solo** documento di integrazione; il documento è numerato progressivamente (`INT/anno/numero`), passa da *Bozza* a *Emesso* e si stampa in PDF.

> **Confine dichiarato.** Il modulo produce il documento come promemoria stampabile con i dati corretti. **Non genera il file XML e non lo trasmette allo SdI**: l'invio telematico resta al software di fatturazione elettronica o al commercialista. Un documento stampato non è un documento trasmesso.

**Limiti dichiarati.** Il modulo non compila l'F24 e non gestisce le operazioni a esigibilità differita.

---

## 8. Dashboard "Salvadanaio Forfettario"

*Fatturazione → Forfettario → Salvadanaio Forfettario* (o Rendicontazione → Salvadanaio Forfettario)

Parametri in testa: **azienda**, **anno di riferimento**, **base di calcolo previsionale** (solo incassato / incassato + previsioni).

### 8.1 Situazione a oggi

Calcolata sul solo fatturato **incassato** nell'anno: fatturato lordo, imponibile, INPS, imposta sostitutiva, salvadanaio, netto in tasca.

### 8.2 Previsione fine anno

Stessi indicatori applicati alla base previsionale selezionata, più:

* **Da accantonare al mese** = salvadanaio previsto ÷ mesi rimanenti dell'anno (l'anno corrente conta il mese in corso; anni passati contano 1 mese).

### 8.3 Entrate previste

| Indicatore | Composizione |
|---|---|
| Fatturato emesso da incassare | Quota di compenso ancora aperta sulle fatture attive dell'anno |
| Lavori da fatturare (nominale) | Somma dei compensi previsti, senza probabilità |
| Lavori da fatturare (ponderato) | Somma dei compensi × probabilità — **è questo il valore usato nelle previsioni** |
| Entrate totali previste | Incassato + emesso da incassare + ponderato |

Due barre di progresso sulla soglia di 85.000 €: quella attuale (incassato) e quella previsionale. Se la previsione supera la soglia mentre l'incassato è ancora sotto, viene mostrato un avviso preventivo.

### 8.4 Uscite e scadenze

| Indicatore | Composizione |
|---|---|
| Scadenze fiscali totali / versate / da versare / scadute | Scadenze con **data di scadenza** nell'anno analizzato, escluse le annullate |
| Prossima scadenza | Prima scadenza aperta con data ≥ oggi, con relativo importo |
| Fatture fornitore da pagare | Residuo delle fatture passive aperte dell'anno |
| Uscite totali previste | Tasse da versare + fatture fornitore aperte |
| Liquidità disponibile | Saldo dei conti collegati ai registri di tipo banca e cassa |
| Saldo conto salvadanaio | Saldo del solo registro dedicato all'accantonamento, se configurato |
| Copertura mancante | Tasse da versare − (saldo salvadanaio se configurato, altrimenti liquidità complessiva) |
| Saldo previsto fine anno | Liquidità + entrate ancora attese − uscite previste |

**Il conto salvadanaio.** Senza un registro dedicato la copertura si misura su tutta la liquidità, spese di vita comprese: un dato ottimista. Configurando un conto separato, la copertura guarda solo quello, e la dashboard offre il pulsante *Accantona sul Salvadanaio*, che prepara il giroconto della quota mensile. La registrazione nasce **in bozza**: è denaro vero, va confermata dopo aver eseguito il bonifico.

**Contributi versati e maturati.** Un riquadro dedicato riporta i contributi effettivamente versati nell'anno, l'imposta che ne deriverebbe e la differenza rispetto al criterio per maturazione (§4.4).

Se il reverse charge è attivo, un riquadro dedicato riporta il numero di fatture estere integrate nell'anno, l'IVA complessiva, la parte ancora da versare e il cumulato degli acquisti intra-UE di beni con avviso al superamento dei 10.000 €. L'IVA in reverse charge è un **dettaglio** delle scadenze fiscali già conteggiate sopra, non un'uscita aggiuntiva.

> **Attenzione all'anno.** Le scadenze sono raggruppate per **data di pagamento**, mentre il campo *Anno di competenza* indica l'anno d'imposta. Le tasse dell'anno N compaiono quindi in massima parte nella dashboard dell'anno N+1: è il comportamento corretto per ragionare in termini di cassa.

### 8.4bis Calendario dei versamenti

Per l'anno solare scelto, mese per mese: residuo delle scadenze aperte con termine nel mese, versato con data nel mese, saldo del conto delle tasse dopo i versamenti partendo dal saldo di oggi (o dalla liquidità, senza conto dedicato). Le scadenze aperte di anni precedenti compaiono in una riga iniziale. La quota mensile indicata è la minima che tiene il saldo non negativo a ogni scadenza, contando i mesi da oggi.

### 8.4ter Controlli di configurazione

La dashboard elenca i dati mancanti per cui il calcolo userebbe un valore di ripiego (coefficiente ATECO, aliquota, quota fissa e minimale INPS, tasso legale dell'anno corrente) e segnala un regime fiscale aziendale diverso da RF19.

### 8.5 Avvisi sull'aliquota agevolata

Se è compilata la *Data Inizio Attività*, la dashboard sorveglia i cinque anni di validità dell'aliquota al 5%:

* **ultimo anno agevolato** → avviso giallo: dall'anno prossimo si passa al 15%;
* **agevolazione scaduta ma aliquota ancora impostata al 5%** → avviso rosso: tutte le stime sono sottodimensionate finché non si aggiorna la configurazione.

---

## 9. Requisiti di permanenza nel regime

Superare gli 85.000 € non è l'unico modo per uscire dal forfettario. La scheda *Requisiti Regime* (una per azienda e anno) registra gli altri due limiti:

| Requisito | Limite | Nota |
|---|---|---|
| Redditi da lavoro dipendente o pensione | 30.000 € | Non si applica se il rapporto di lavoro è cessato nell'anno (flag dedicato) |
| Spese per personale e collaboratori | 20.000 € lordi | Comprende dipendenti, collaboratori e compensi a soci |

Il superamento di uno dei due comporta l'uscita dal regime **dall'anno successivo**. I valori vanno inseriti a mano — Odoo non conosce i redditi personali del titolare — e la dashboard segnala sia il superamento sia la scheda non ancora compilata.

---

## 10. Simulatore "cosa succede se"

Risponde alla domanda pratica: *se incasso altri X entro il 31 dicembre, cosa cambia?*

Input: anno, punto di partenza (solo incassato oppure incassato + previsioni), incasso aggiuntivo da simulare.

Output: fatturato, imponibile, INPS, imposta, tasse e netto dello scenario simulato, differenza rispetto alla situazione attuale, **prelievo effettivo sull'incasso extra** (quanta parte di ogni euro aggiuntivo se ne va in tasse) e margine residuo sugli 85.000 €, con avviso se lo scenario sfonda la soglia.

Serve a decidere se accettare un lavoro adesso o spostarne l'incasso all'anno successivo. Non modifica alcun dato: è un calcolo temporaneo.

---

## 10bis. Andamento e quadro annuale

### Andamento entrate e uscite

*Fatturazione → Forfettario → Analisi e Fine Anno → Andamento Entrate e Uscite*

Grafico, pivot ed elenco su un'unica base che mette insieme quattro sorgenti, con le entrate in positivo e le uscite in negativo:

| Tipo di flusso | Origine | Data usata |
|---|---|---|
| Fatturato Emesso | Fatture cliente registrate, marca da bollo esclusa | Data documento |
| Lavoro da Fatturare | Lavori previsti aperti, importo **ponderato** | Incasso previsto |
| Scadenza Fiscale | Scadenze non annullate, importo dovuto | Data di scadenza |
| Fattura Fornitore da Pagare | Fatture passive aperte, residuo | Data documento |

È una vista di sola lettura: non si crea né si modifica nulla da qui. Serve a vedere i mesi vuoti e i mesi di picco prima di viverli.

**Cumulato verso gli 85.000 €.** Sulle sole righe di fatturato emesso la vista calcola il progressivo dall'inizio dell'anno e il margine residuo sulla soglia. Il progressivo riparte a ogni anno d'imposta. Si apre dalla dashboard, dal pulsante accanto alle barre di progresso.

### Quadro fiscale annuale

*Fatturazione → Forfettario → Analisi e Fine Anno → Quadro Fiscale Annuale*

Un PDF da consegnare al commercialista, con anno a scelta (di default quello appena chiuso):

* riepilogo di fatturato, imponibile, contributi, imposta, totale e netto;
* elenco delle fatture che hanno concorso al reddito, con quanto è stato incassato di ciascuna nell'anno;
* scadenze di competenza dell'anno con dovuto, versato e residuo;
* versamenti effettuati nell'anno solare, con riferimento F24 e quota INPS;
* IVA in reverse charge dovuta nell'anno, se presente.

Segue il **prospetto per la dichiarazione**: LM22 compensi e coefficiente, LM34 reddito lordo, LM35 contributi versati nell'anno, LM36/LM38 reddito netto, LM39 imposta, LM45 acconti, LM46/LM47 debito o credito; per artigiani e commercianti anche reddito, minimale, eccedenza, contributi e saldo del quadro RR. Il prospetto usa sempre il criterio *versato*.

**Scarica Pacchetto (zip)**: Quadro Fiscale in PDF, allegati delle fatture emesse (dell'anno e di anni precedenti incassate nell'anno) e delle fatture fornitori dell'anno, `fatture_emesse.csv`, `fatture_fornitori.csv`, `versamenti.csv`.

Il documento dichiara **quale criterio di cassa e quale criterio di deduzione** erano attivi al momento della stampa: senza quel dato i numeri non sono confrontabili con altri anni.

---

## 11. Casi d'uso

**UC-01 · Configurare il regime.** Il titolare imposta coefficiente ATECO, aliquota imposta, cassa INPS e — se artigiano o commerciante — quota fissa, minimale ed eventuale riduzione 35%.

**UC-02 · Emettere una fattura.** Alla creazione la dicitura di legge è già presente; superati 77,47 € il bollo viene aggiunto in automatico.

**UC-03 · Pianificare i lavori acquisiti.** L'utente registra i lavori concordati con probabilità e data di incasso attesa; la dashboard li somma alle entrate previste.

**UC-04 · Capire quanto accantonare.** Dalla dashboard l'utente legge il salvadanaio previsto a fine anno e la quota mensile da mettere da parte.

**UC-05 · Generare lo scadenziario.** Dalla dashboard l'utente genera saldi e acconti stimati; li ritrova in elenco e in calendario, filtrabili per stato.

**UC-06 · Registrare un versamento.** Pagato l'F24, l'utente segna la scadenza come pagata (o inserisce un importo parziale) e la registra con il riferimento del modello.

**UC-07 · Controllare la copertura.** L'utente confronta le tasse ancora da versare con la liquidità disponibile e legge la copertura mancante.

**UC-08 · Sorvegliare la soglia.** Le barre di progresso in dashboard e la guardia in fattura segnalano l'avvicinamento agli 85.000 € prima che sia troppo tardi per intervenire.

**UC-09 · Decidere se accettare un lavoro.** L'utente simula l'incasso aggiuntivo e vede quanto ne resta al netto delle tasse e quanto si avvicina alla soglia.

**UC-10 · Non dimenticare una scadenza.** I promemoria automatici recapitano un'attività al responsabile prima della scadenza e in caso di ritardo.

**UC-11 · Controllare i requisiti diversi dal fatturato.** L'utente compila la scheda requisiti dell'anno; la dashboard avvisa se i limiti su redditi e spese per personale sono superati.

**UC-12 · Pagare l'IVA sui servizi esteri.** L'utente registra la fattura di un fornitore cloud estero: il modulo la classifica, calcola l'IVA da integrare e la fa confluire nella scadenza del 16 del mese successivo, con promemoria automatico.

**UC-13 · Accantonare davvero.** Configurato un conto dedicato, ogni mese l'utente preme *Accantona sul Salvadanaio*, controlla il giroconto proposto e lo conferma dopo aver eseguito il bonifico.

**UC-14 · Ridurre gli acconti in un anno magro.** Il fatturato dell'anno prossimo si preannuncia più basso: l'utente sceglie il metodo previsionale e rigenera le scadenze, ottenendo acconti proporzionati alla stima.

**UC-15 · Chiudere l'anno con il commercialista.** A gennaio l'utente stampa il Quadro Fiscale Annuale e lo invia: un solo documento al posto di tre esportazioni.

**UC-16 · Integrare una fattura estera.** Registrata la fattura del fornitore estero, l'utente genera il documento di integrazione, ne verifica il tipo (TD17/TD18/TD19) e lo stampa per l'invio telematico.

**UC-17 · Chiudere una scadenza pagata.** Pagato l'F24, l'utente apre la scadenza, preme *Registra Versamento*, sceglie l'uscita bancaria corrispondente e conferma.

---

## 12. Assunzioni e limiti noti

1. Con il criterio per **data documento** (non più il default) una fattura di dicembre incassata a gennaio resta nell'anno di emissione. Il criterio per incasso effettivo non ha questo limite, ma dipende dalla qualità delle riconciliazioni: pagamenti non riconciliati non risultano incassati.
2. La quota ancora da incassare di una fattura parzialmente pagata è calcolata in proporzione al residuo sul totale. Le *Entrate Previste* restano ancorate alla data documento: una fattura dell'anno scorso ancora aperta non compare fra le entrate attese di quest'anno.
3. Le date delle scadenze sono quelle ordinarie: proroghe, slittamenti per festività e rateazioni non sono gestiti.
4. Il criterio per cassa nella deduzione dei contributi si basa sulle scadenze marcate come pagate nel modulo: se i versamenti non vengono registrati, la deduzione risulta nulla (§4.4).
5. La liquidità considera i conti predefiniti dei registri banca e cassa: conti di liquidità non collegati a un registro non sono conteggiati.
6. La stima usata dal metodo previsionale vale quanto valgono i lavori previsti inseriti: è responsabilità dell'utente tenerli aggiornati, e versare meno del dovuto espone a sanzioni.
7. La guardia sulle soglie misura il **fatturato emesso** dell'anno, non l'incassato: è un indicatore prudenziale, mentre la verifica di legge si fa sui ricavi percepiti.
8. I dati dei requisiti di permanenza (redditi da lavoro dipendente, spese per personale) sono inseriti manualmente: il modulo non può ricavarli dalla contabilità.
9. Il documento di integrazione viene prodotto ma **non trasmesso**: il modulo non genera il file XML per lo SdI né la delega F24. La natura dell'acquisto (servizi o beni) va confermata dall'utente.
10. Il giroconto di accantonamento viene creato **in bozza** e non viene mai confermato dal modulo: nessun movimento di denaro parte da qui.
11. La vista *Andamento* somma importi in valuta aziendale senza conversione dei documenti in valuta estera diversa da quella della società.
12. Le stime restano tali: la suite di test automatici garantisce che le formule facciano quello che questo documento dichiara, non che le regole dichiarate siano aggiornate all'ultima circolare.

---

* L'importazione dei movimenti bancari non riconcilia gli incassi con le fatture.
* Il calendario delle scadenze conosce le festività nazionali, non quelle locali.

## 13. Riferimenti normativi

* L. 190/2014, art. 1, commi 54-89 — Regime forfettario (documenti datati fino al 31/12/2026)
* D.Lgs. 117/2026, artt. 232-243 — Regime forfettario nel Testo Unico delle imposte sui redditi (dal 01/01/2027)
* D.Lgs. 10/2026 — Testo Unico IVA (dal 01/01/2027): art. 157 regime forfettario, art. 64 reverse charge
* L. 197/2022 — Innalzamento della soglia a 85.000 € e uscita immediata oltre 100.000 €
* D.M. 17/06/2014 — Imposta di bollo assolta in modo virtuale
* L. 662/1996, art. 1, comma 212 — Rivalsa del 4% per gli iscritti alla Gestione Separata
* D.P.R. 633/1972, artt. 7-ter e 17 c. 2 — Territorialità dei servizi e reverse charge del committente (fino al 31/12/2026)
* D.L. 331/1993, art. 38 c. 5 lett. c) — Soglia di 10.000 € per gli acquisti intra-UE di beni
* Circolari INPS annuali — Aliquote, minimali e massimali contributivi

Aliquote, minimali e importi sono parametrici: vanno aggiornati in configurazione a ogni variazione normativa.
