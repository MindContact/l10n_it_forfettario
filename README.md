# Italia · Regime Forfettario

Modulo Odoo 18 che estende la contabilità italiana (`l10n_it`, `l10n_it_edi`) con automazioni, pianificazione fiscale e previsioni per professionisti e piccole imprese in **Regime Forfettario**.

L'idea è una sola: sapere sempre quanto hai incassato, quanto devi mettere da parte e quando devi pagare — senza uscire dall'ERP.

> [!WARNING]
> **Questo modulo non sostituisce il commercialista.** Imposte, contributi, scadenze, ravvedimenti e prospetti sono **stime** per organizzarsi e mettere da parte i soldi. Per la dichiarazione dei redditi e per i versamenti **valgono solo i dati del commercialista**: se un numero del modulo è diverso dal suo, ha ragione lui.

[![Odoo](https://img.shields.io/badge/Odoo-18.0-purple)](https://www.odoo.com) [![Licenza](https://img.shields.io/badge/licenza-LGPL--3-blue)](https://www.gnu.org/licenses/lgpl-3.0)

---

## 📚 Documentazione

| Documento | Per chi | Contenuto |
|---|---|---|
| [Guida all'installazione](doc/installazione.md) | Chi installa o aggiorna | Requisiti, installazione, prima configurazione, aggiornamento, disinstallazione |
| [Guida Utente](doc/guida_utente.md) | Chi usa Odoo ogni giorno | Configurazione iniziale, uso quotidiano, lettura della dashboard, FAQ |
| [Documentazione Funzionale](doc/documentazione_funzionale.md) | Analisti e commercialisti | Regole di calcolo, formule, casi d'uso, cicli di vita, limiti dichiarati |
| [Documentazione Tecnica](doc/documentazione_tecnica.md) | Sviluppatori e integratori | Architettura, modelli, campi, metodi, sicurezza, punti di estensione |
| [Changelog](CHANGELOG.md) | Chi aggiorna il modulo | Modifiche di ogni versione |
| [Contribuire](CONTRIBUTING.md) | Chi propone modifiche | Segnalazioni, regole del codice, test richiesti |

---

## 🚀 Funzionalità

> I percorsi dei menu sono quelli di Odoo Community, dove l'app si chiama **Fatturazione**. Con Odoo Enterprise e l'app Contabilità installata, lo stesso menu si chiama *Contabilità*.

### 1. Configurazione fiscale dedicata

*Fatturazione → Configurazione → Impostazioni → Regime Forfettario (Italia)*

* **Coefficiente di redditività ATECO** per la base imponibile.
* **Imposta sostitutiva** 5% (start-up) o 15% (ordinaria).
* **Gestione previdenziale INPS**: *Gestione Separata* (aliquota percentuale) oppure *Artigiani e Commercianti* (quota fissa, minimale configurabile, eccedenza, riduzione 35%).
* **Diritto camerale** annuo, che confluisce nello scadenziario.

### 2. Automazione della fatturazione

* **Rivalsa INPS 4%** automatica per la Gestione Separata: riga calcolata, aggiornata e rimossa insieme al flag. Concorre al reddito, quindi resta dentro i calcoli fiscali.
* **Marca da bollo automatica**: riga da 2 € esente IVA aggiunta e rimossa in automatico attorno alla soglia di 77,47 €.
* **Bollo a carico del cliente o proprio**: l'impostazione *Addebita il Bollo al Cliente* decide se oltre 77,47 € la fattura riceve la riga da 2 € o se il bollo viene solo dichiarato nella fattura elettronica.
* **Dicitura di legge** inserita nelle note di ogni nuova fattura (fino al 31/12/2026 art. 1 commi 54-89 L. 190/2014; dal 1° gennaio 2027 art. 234 D.Lgs. 117/2026 e art. 157 D.Lgs. 10/2026, in base alla data del documento; più assolvimento bollo).
* **Natura IVA** N2.2 supportata in sinergia con `l10n_it_edi`.
* **Compenso Forfettario**: campo su ogni fattura con l'imponibile al netto del bollo, base di tutti i calcoli del modulo.
* **Guardia sulle soglie**: banner e avviso già in bozza quando il fatturato dell'anno si avvicina agli 85.000 € o supera 85.000 / 100.000 €. Avvisa, non blocca.

### 3. Dashboard "Salvadanaio Forfettario"

*Fatturazione → Forfettario → Salvadanaio Forfettario*

* **Situazione a oggi** sul solo incassato: fatturato (con la quota da fatture di anni precedenti riscosse nell'anno, mostrata a parte), imponibile, INPS, imposta, salvadanaio, netto in tasca.
* **Previsione fine anno** includendo fatture da incassare e lavori da fatturare, con la **quota mensile da accantonare**.
* **Alert soglia 85.000 €** su doppia barra di progresso: consuntivo e previsione.
* **Copertura**: tasse ancora da versare a confronto con la liquidità di banca e cassa, più il saldo previsto a fine anno.
* Selettore della base di calcolo: *solo incassato* oppure *incassato + previsioni*.
* In cima, **Il Conto delle Tasse** (conto salvadanaio, saldo, tasse da versare, copertura mancante) e **Prossimo Versamento**, con i pulsanti per accantonare, impostare il conto e aprire lo scadenziario.

### 4. Scadenziario Tasse

*Fatturazione → Forfettario → Scadenziario Tasse*

Ogni tassa da pagare è un record con scadenza, importo, residuo, stato e riferimento F24.

* **Generazione automatica** dalla dashboard:
  * saldo imposta sostitutiva (30/06 anno successivo) e acconti in due rate (30/06 e 30/11), 50% / 50% oppure 40% / 60% secondo l'impostazione *Ripartizione Acconti d'Imposta*; rata unica sotto 257,52 €, nessun acconto sotto 51,65 €;
  * Gestione Separata: saldo più acconto pari all'80% del dovuto, in due rate;
  * Artigiani e Commercianti: quattro rate della quota fissa (16/05, 20/08, 16/11, 16/02) più saldo e acconti (100%, due rate) sull'eccedenza del minimale;
  * il saldo è al netto degli acconti dell'anno; un eventuale credito riduce gli acconti dell'anno dopo;
  * parametri INPS (aliquota, quota fissa, minimale) registrabili anno per anno;
  * diritto camerale, se configurato.
  * imposta di bollo sulle fatture elettroniche: versamenti trimestrali, con l'accorpamento dei trimestri sotto 5.000 €.
* Le scadenze **pagate o inserite a mano non vengono mai sovrascritte** dalla rigenerazione.
* **Rateazione** di saldo e primo acconto: rate mensili al 16, interessi del 4% annuo, una scadenza per rata e una per i suoi interessi.
* **Ravvedimento operoso**: sanzione ridotta secondo il ritardo e interessi legali anno per anno, con i codici tributo F24.
* **Promemoria automatici**: un'attività al responsabile 15 e 5 giorni prima (giorni configurabili) e in caso di ritardo, senza duplicati.
* Viste **elenco e calendario**, filtri *Da pagare / Scadute / Prossimi 90 giorni*, versamenti parziali, registro conversazioni, alert in dashboard sugli importi scaduti.

> Date e percentuali sono stime indicative: proroghe, rateazioni e minimali vanno sempre verificati con il commercialista.

Le date tengono conto del calendario: un termine che cade di sabato, domenica o in una festività nazionale slitta al primo giorno lavorativo, e i versamenti dal 1° al 20 agosto vanno al 20.

### 5. Lavori da Fatturare (entrate previste)

*Fatturazione → Forfettario → Lavori da Fatturare*

* Cliente, compenso previsto e **probabilità di incasso** (l'importo ponderato alimenta le previsioni).
* Data di fatturazione prevista e **data di incasso prevista**: essendo il forfettario un regime per cassa, è l'incasso a determinare l'anno d'imposta.
* Pulsante **Crea Fattura**: genera la fattura cliente in bozza, collega il lavoro e ne aggiorna lo stato — nessun doppio conteggio tra previsto e fatturato.
* Confluiscono nelle *Entrate Previste* della dashboard e quindi nelle tasse da accantonare.

### 6. Simulatore "cosa succede se"

*Fatturazione → Forfettario → Strumenti → Simulatore Fiscale*

Quanto mi resta se incasso altri X entro dicembre? Il simulatore risponde con tasse, netto, **prelievo effettivo sull'incasso extra** e margine residuo sugli 85.000 €, avvisando se lo scenario fa uscire dal regime. Non salva né modifica nulla.

### 7. Sorveglianza del regime

* **Requisiti di permanenza** (*Fatturazione → Forfettario → Analisi e Fine Anno → Requisiti Regime*): scheda annuale per i limiti che non dipendono dal fatturato — 30.000 € di redditi da lavoro dipendente o pensione, 20.000 € lordi di spese per personale. La dashboard segnala superamenti e schede mancanti.
* **Scadenza dell'aliquota al 5%**: indicando la data di inizio attività, la dashboard avvisa nell'ultimo anno agevolato e se l'agevolazione è scaduta ma l'aliquota è rimasta al 5% (stime sottodimensionate).

### 8. IVA sugli acquisti esteri (reverse charge)

Chi compra servizi da fornitori esteri — cloud, SaaS, consulenze — è debitore d'imposta in Italia: deve integrare la fattura e versare l'IVA con F24 entro il **16 del mese successivo**, senza poterla detrarre.

* **Classificazione automatica** delle fatture fornitore per area (Italia / UE / Extra-UE) e oggetto (servizi / beni), a partire dal paese del contatto.
* **Calcolo dell'IVA da integrare** con aliquota configurabile e imponibile convertito in valuta aziendale.
* **Scadenze mensili** generate e mantenute aggiornate da un'operazione pianificata, con l'elenco delle fatture che le compongono e i promemoria dello scadenziario.
* **Soglia dei 10.000 €** sugli acquisti intra-UE di beni monitorata a parte, con avviso in dashboard.

* **Aliquote per riga**: un'unica fattura può contenere operazioni ad aliquote diverse, e l'imposta è la somma dei calcoli di riga.
* **Documento di integrazione TD17 / TD18 / TD19**: generato dalla fattura estera, numerato e stampabile in PDF.

> Il documento di integrazione è un promemoria stampabile con i dati corretti. Il modulo **non genera il file XML e non lo trasmette allo SdI**, e non compila la delega F24.

### 9. Principio di cassa reale

Il fatturato dell'anno si ricava dalle **riconciliazioni bancarie**: una fattura di dicembre incassata a gennaio è reddito dell'anno nuovo, e gli incassi parziali pesano per la quota realmente riscossa. Resta disponibile il criterio per data documento, più rapido ma approssimativo.

### 10. Conto Salvadanaio dedicato

Indicando un registro riservato all'accantonamento, la **copertura delle tasse si misura su quel saldo** e non su tutta la liquidità — che comprende anche i soldi per vivere. Il pulsante *Accantona sul Salvadanaio* prepara il giroconto della quota mensile, lasciandolo in bozza: il denaro lo si muove in banca, non in Odoo.

Il conto si imposta dal Salvadanaio (*Imposta il Conto Salvadanaio*), anche con i soldi che ci sono già. All'incasso di ogni fattura un'attività ricorda la quota da spostare. Quando paghi un F24 da quel conto, *Registra Versamento* scrive l'uscita: il saldo in Odoo scende insieme a quello vero. La scheda *Calendario Versamenti* mostra mese per mese cosa uscirà e se il saldo basta.

### 11. Acconti storici o previsionali

Gli acconti si calcolano sull'imposta dell'anno (metodo storico) oppure sulla stima dell'anno successivo, ricavata dai lavori con incasso previsto. Utile quando il fatturato cala, con l'avviso esplicito che versare meno del dovuto è sanzionabile.

### 12. Contributi maturati e versati

La deduzione dei contributi segue il criterio scelto — maturazione (prudenziale) o cassa (aderente alla norma) — ma la dashboard mostra **sempre entrambi i risultati e la differenza**: sono due letture dello stesso anno.

### 13. Chiusura delle scadenze dai movimenti bancari

Pagato l'F24, il pulsante *Registra Versamento* sulla scadenza propone le uscite di banca e cassa compatibili — importo, data vicina alla scadenza, movimento non già usato altrove — e chiude la scadenza con un clic. Versamenti parziali ammessi: la scadenza resta aperta per il residuo.

Per più scadenze insieme: *Abbina Versamenti alla Banca* legge gli addebiti F24 incollati dall'estratto conto (`data; importo; descrizione`) e chiude il gruppo di scadenze la cui somma coincide con ciascun addebito, con anteprima prima di applicare.

*Importa Movimenti Bancari* (*Fatturazione → Forfettario → Strumenti*) carica l'elenco dei movimenti esportato dalla banca, in Excel o CSV: riconosce da solo le colonne (data, descrizione, importo oppure accrediti e addebiti), mostra un controllo prima di scrivere e salta ciò che è già in contabilità. Serve ad avere il saldo vero dei conti; non riconcilia le fatture.

### 14. Andamento e quadro annuale

* **Andamento Entrate e Uscite**: grafico e pivot su un'unica base che unifica fatturato emesso, lavori da fatturare, scadenze fiscali e fatture fornitore. Entrate in positivo, uscite in negativo.
* **Cumulato verso gli 85.000 €**: progressivo del fatturato emesso e margine residuo sulla soglia, mese per mese.
* **Quadro Fiscale Annuale**: PDF da consegnare al commercialista con incassato, elenco fatture, imposte e contributi stimati, versamenti effettuati e residui — e l'indicazione dei criteri di calcolo attivi. In coda il **prospetto per la dichiarazione** (quadro LM, e RR per artigiani e commercianti), con i contributi versati nell'anno.
* **Pacchetto per il commercialista**: uno zip con il Quadro Fiscale, gli allegati delle fatture emesse e ricevute, deleghe e quietanze degli F24 e gli elenchi CSV di fatture e versamenti.
* **F24 Versati**: archivio degli F24 pagati, con i file e le scadenze che ciascuno copre.

### 15. Altri aiuti

* **Simulatore inverso**: dal netto desiderato all'incasso necessario.
* **Accantonamento per fattura**: ogni fattura di vendita mostra la quota da spostare sul salvadanaio e il pulsante per farlo.
* **Avviso ritenuta**: una fattura fornitore con ritenuta d'acconto viene segnalata, perché il forfettario non è sostituto d'imposta.
* **Riduzione INPS 35%**: data della domanda annotata accanto alla spunta.

* **Avviso di configurazione**: il Salvadanaio segnala i dati mancanti che falserebbero i numeri (coefficiente ATECO, parametri INPS, tasso legale dell'anno) e il regime fiscale diverso da RF19.
* **Tassi di interesse legale** aggiornabili da *Forfettario → Configurazione*, senza attendere una nuova versione.

### 16. Guida integrata

*Fatturazione → Forfettario → Guida*: le istruzioni d'uso dentro Odoo, una scheda per fase (configurazione, fattura, lavori da fatturare, salvadanaio, scadenze, acquisti esteri, fine anno, routine), con i pulsanti che aprono le schermate descritte. Il testo si adatta alla configurazione dell'azienda.

---

In *Fatturazione → Forfettario → Versione e Novità* si leggono la versione installata e il changelog.

## 🔌 Modulo companion

[`l10n_it_forfettario_sale`](https://github.com/MindContact/l10n_it_forfettario_sale) — ponte con gli ordini di vendita: alla conferma di un ordine crea il lavoro previsto, alla fatturazione lo chiude. Si installa da solo se nel database ci sono sia `sale` sia questo modulo. Vive in un repository separato per non aggiungere `sale` alle dipendenze di base.

---

## 📦 Installazione

Serve Odoo 18.0 (Community o Enterprise) con i moduli `account`, `mail`, `l10n_it` e `l10n_it_edi`.

```bash
cd /percorso/dei/tuoi/addons
git clone -b 18.0 https://github.com/MindContact/l10n_it_forfettario.git
```

1. Controlla che la cartella che contiene `l10n_it_forfettario` sia in `addons_path`.
2. Riavvia il server Odoo.
3. Attiva la modalità sviluppatore e fai clic su **Aggiorna lista app**.
4. Cerca **Italia - Regime Forfettario** e installa.
5. Apri *Fatturazione → Configurazione → Impostazioni → Regime Forfettario (Italia)* e compila i parametri fiscali.

Passi completi, Docker, prima configurazione e disinstallazione: [guida all'installazione](doc/installazione.md).

Da riga di comando:

```bash
odoo-bin -d <database> -i l10n_it_forfettario --stop-after-init   # installazione
odoo-bin -d <database> -u l10n_it_forfettario --stop-after-init   # aggiornamento
```

Dopo ogni aggiornamento leggi il [CHANGELOG](CHANGELOG.md): le note che richiedono un controllo manuale sono indicate lì.

### Compatibilità con OCA `l10n-italy`

Il modulo si appoggia alla localizzazione italiana standard di Odoo (`l10n_it`, `l10n_it_edi`), la stessa su cui si basano i moduli OCA della serie 18.0.

* Con `l10n_it_edi_extension` (e le sue dipendenze) installato, la suite del modulo passa per intero.
* Con `l10n_it_account_stamp` installato **il bollo lo gestisce il modulo OCA**: questo modulo non aggiunge la sua riga e non scrive i *Dati Bollo*, e l'impostazione *Addebita il Bollo al Cliente* resta senza effetto. Il bollo OCA va configurato a parte (prodotto bollo, imposte e soglia di 77,47 €). Compenso, rivalsa e scadenze trimestrali del bollo continuano a funzionare.

Gli altri moduli OCA non sono stati provati.

---

## 🧪 Test

```bash
odoo-bin -d <database> -i l10n_it_forfettario --test-enable --test-tags /l10n_it_forfettario --stop-after-init
```

218 test sul modulo base e 10 sul companion, con parametri fiscali scelti perché ogni conto sia verificabile a mente. Coprono la formula fiscale, il principio di cassa dalle riconciliazioni, le righe automatiche in fattura, il reverse charge, lo scadenziario e i suoi promemoria, la dashboard e i report. Dettaglio in [documentazione tecnica §12](doc/documentazione_tecnica.md).

---

## 🛠 Dipendenze

* **Odoo 18.0**
* `account` — contabilità di base
* `l10n_it` — piano dei conti e localizzazione Italia
* `mail` — attività e registro conversazioni sulle scadenze
* `l10n_it_edi` — fatturazione elettronica italiana

---

## ⚠️ Avvertenza

**Questo modulo non sostituisce il commercialista.** Tutti gli importi calcolati (imposte, contributi, scadenze, prospetto del quadro LM) sono **stime** basate sui parametri configurati e sulle regole ordinarie. Per la dichiarazione dei redditi e per i versamenti valgono solo i dati del commercialista: se un numero del modulo è diverso dal suo, ha ragione lui. Il modulo non genera né trasmette deleghe F24. Ravvedimento e rateazione sono calcoli di supporto: tassi, sanzioni e importi vanno confrontati con il commercialista prima del versamento.

---

## 👤 Autore

Modulo ideato e sviluppato da [MindContact](https://www.mindcontact.net).

## 🐞 Segnalazioni

Bug e richieste: [issue su GitHub](https://github.com/MindContact/l10n_it_forfettario/issues). Indica versione del modulo, cassa previdenziale configurata e i passi per riprodurre il problema, senza dati reali di clienti o importi riconoscibili.

Vulnerabilità: non aprire una issue pubblica, segui [SECURITY.md](SECURITY.md). Per proporre modifiche: [CONTRIBUTING.md](CONTRIBUTING.md).

## 📄 Licenza

[LGPL-3](LICENSE).
