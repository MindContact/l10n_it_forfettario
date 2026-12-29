# Guida Utente — Il tuo Salvadanaio Forfettario

Modulo: `l10n_it_forfettario` · Odoo 18
Per chi usa Odoo ogni giorno: professionisti, artigiani, commercianti in regime forfettario.

---

> [!WARNING]
> **Questo modulo non sostituisce il commercialista.** Imposte, contributi, scadenze, ravvedimenti e prospetti sono **stime** per organizzarsi e mettere da parte i soldi. Per la dichiarazione dei redditi e per i versamenti **valgono solo i dati del commercialista**: se un numero del modulo è diverso dal suo, ha ragione lui.

---

## In breve

Questo modulo risponde a cinque domande:

1. **Quanto ho incassato davvero quest'anno?**
2. **Quanto devo mettere da parte per le tasse?**
3. **Quando devo pagare, e quanto?**
4. **Quanto entrerà ancora, considerando i lavori che devo ancora fatturare?**
5. **Ho un'IVA da versare sui servizi che compro all'estero?**

Tutto si trova in *Fatturazione → Forfettario*.

> I percorsi dei menu sono quelli di Odoo Community, dove l'app si chiama **Fatturazione**. Con Odoo Enterprise e l'app Contabilità installata, lo stesso menu si chiama *Contabilità*.

> Una versione breve di questa guida è dentro Odoo: *Fatturazione → Forfettario → Guida*. Ogni scheda ha i pulsanti che aprono la schermata di cui parla, e il testo si adatta alla tua configurazione (per esempio chi paga il bollo).

---

## 1. Prima configurazione (una volta sola)

Vai in **Fatturazione → Configurazione → Impostazioni** e scorri fino a *Regime Forfettario (Italia)*.

1. Attiva **Regime Forfettario**.
2. Inserisci il **Coefficiente ATECO** del tuo codice attività (es. 78 per i servizi professionali, 67 per lo sviluppo software, 40 per il commercio).
3. Scegli l'**Imposta Sostitutiva**: 5% nei primi cinque anni se hai i requisiti da start-up, altrimenti 15%.
4. Scegli la **Cassa INPS**:
   * *Gestione Separata* → indica l'aliquota (es. 26,07%).
   * *Artigiani e Commercianti* → indica la quota fissa annua, il minimale e, se l'hai richiesta, la riduzione del 35%.
5. Se paghi il **diritto camerale**, inserisci l'importo annuo.
6. Inserisci la **Data Inizio Attività**: serve a sapere quando scade l'aliquota agevolata al 5%.
7. Se vuoi essere avvisato delle scadenze, controlla i giorni di **preavviso** (default: 15 e 5 giorni prima). Metti 0 per disattivare un avviso.
8. Se sei in Gestione Separata e addebiti la **rivalsa INPS 4%** ai clienti, attiva il flag.
9. Se compri servizi da fornitori esteri (cloud, SaaS, consulenze), attiva **Reverse Charge Acquisti Esteri**: vedi il §9.
10. Se hai un **conto separato per le tasse** (e dovresti averlo), indicalo in *Conto Salvadanaio Fiscale*.
11. Lascia gli altri tre parametri come li trovi, a meno che il commercialista non dica altro: *Criterio di Cassa* su **incasso effettivo**, *Deduzione Contributi* su **maturato** e *Ripartizione Acconti d'Imposta* in **due rate uguali** sono le impostazioni giuste per quasi tutti. Il §12 spiega quando cambiarle.
12. Salva.

> Aliquote e minimali cambiano ogni anno: ricontrolla questa schermata a gennaio, dopo la circolare INPS.

---

## 2. Fatturare (non devi fare nulla di speciale)

Emetti le fatture come sempre. Il modulo pensa a:

* aggiungere la **rivalsa INPS 4%** se hai attivato il flag (Gestione Separata);
* gestire la **marca da bollo** da 2 € quando superi 77,47 €: la dichiara nella fattura elettronica e, se in Impostazioni lasci attivo *Addebita il Bollo al Cliente*, aggiunge la riga a carico del cliente (e la toglie se scendi sotto). Se lo spegni il bollo resta a carico tuo e il totale non cambia;
* scrivere in fattura la **dicitura di legge** obbligatoria del regime forfettario.

Su ogni fattura trovi il campo **Compenso Forfettario**: è l'imponibile senza il bollo, cioè la cifra che conta davvero per le tue tasse. La rivalsa invece è inclusa, perché anche quella fa reddito.

### L'avviso sulla soglia

Mentre compili la fattura, il modulo somma quanto hai già fatturato quest'anno e ti avvisa:

* **banner giallo** quando ti avvicini agli 85.000 € (dal 90% in su), con quanto ti manca;
* **banner rosso e finestra di avviso** se con questa fattura superi gli 85.000 € (esci dal regime dall'anno prossimo) o i 100.000 € (esci subito).

Non ti blocca mai: decidi tu se emetterla ora o a gennaio. Il punto è che lo decidi *sapendolo*.

---

## 3. Registrare i lavori che devi ancora fatturare

![Lavori da fatturare](../static/description/guide/lavori.png)

*Fatturazione → Forfettario → Lavori da Fatturare → Nuovo*

Serve per avere il quadro completo dell'anno, non solo di quello che hai già fatturato.

| Campo | Cosa scrivere |
|---|---|
| Descrizione lavoro | Es. "Sviluppo modulo Odoo — fase 2" |
| Cliente | Serve quando creerai la fattura |
| Compenso previsto | Quanto ti aspetti di incassare, senza bolli |
| Probabilità (%) | 100 se è certo, meno se è ancora una trattativa |
| Fatturazione prevista | Quando pensi di emettere la fattura |
| Giorni di pagamento | 30, 60… propone da solo la data di incasso |
| **Incasso previsto** | **La data più importante**: determina in quale anno pagherai le tasse su questo lavoro |

Perché l'incasso conta più della fattura? Perché il forfettario paga le tasse **per cassa**: un lavoro fatturato a dicembre e incassato a gennaio finisce nelle tasse dell'anno dopo.

### Quando arriva il momento di fatturare

Apri il lavoro e premi **Crea Fattura**: Odoo genera la fattura cliente in bozza, già con bollo e dicitura. Il lavoro passa a *Fatturato* e sparisce dalle entrate previste — nessun rischio di contare due volte lo stesso importo.

---

## 4. La dashboard: leggere il Salvadanaio

![Il Salvadanaio con dati di esempio](../static/description/guide/salvadanaio.png)

*Fatturazione → Forfettario → Salvadanaio Forfettario*

In alto scegli l'**anno** e la **base di calcolo**:

* *Solo incassato* → prudenza massima, guardi solo i soldi già entrati.
* *Incassato + previsioni* → il quadro completo dell'anno (impostazione consigliata).

### Situazione a oggi

Cosa è successo finora, sui soli incassi:

| Voce | Significato |
|---|---|
| Fatturato Lordo (Incassato) | Quanto hai davvero incassato quest'anno |
| di cui da Fatture di Anni Precedenti | La parte di quell'incassato che viene da fatture datate prima: per cassa fa reddito nell'anno in cui la incassi. È già compresa nella riga sopra |
| Imponibile Fiscale | La parte tassabile, dopo il coefficiente ATECO |
| INPS Stimata | Contributi maturati |
| Imposta Sostitutiva | La tua "IRPEF" forfettaria |
| **Da mettere nel Salvadanaio** | INPS + imposta: la cifra da tenere da parte |
| Netto in Tasca | Quello che ti resta davvero |

### Previsione fine anno

Le stesse voci, ma proiettate a dicembre includendo fatture da incassare e lavori da fatturare. La riga da guardare ogni mese:

> **Da Accantonare al Mese** — dividi le tasse previste per i mesi che restano. Metti da parte questa cifra ogni mese e a giugno non avrai sorprese.

### Scheda "Entrate Previste"

Ti dice **da dove arriveranno** i soldi dell'anno:

* quanto hai già incassato;
* quanto hai fatturato ma non ancora incassato;
* quanto vale il lavoro non ancora fatturato (in versione piena e ponderata per probabilità).

Le due barre di progresso mostrano quanto sei vicino alla soglia degli **85.000 €**: la prima sull'incassato, la seconda sulla previsione. Se la seconda si accende prima della prima, hai tempo per decidere se spostare incassi all'anno successivo.

### Scheda "Uscite e Scadenze"

Il rovescio della medaglia:

* tasse totali dell'anno, già versate, ancora da versare, **scadute**;
* la **prossima scadenza** con relativo importo;
* fatture fornitore ancora da pagare;
* **Liquidità Disponibile**: quanto hai su banca e cassa;
* **Copertura Mancante**: quanto ti manca oggi per pagare le tasse aperte — se è zero, sei coperto;
* **Saldo Previsto Fine Anno**: come chiuderai l'anno se tutto va come previsto.

---

### Scheda "Calendario Versamenti"

![Il calendario dei versamenti](../static/description/guide/calendario.png)

Risponde alla domanda «cosa esce dal conto quest'anno, e quando?». Per ogni mese dell'anno solare vedi quanto c'è da versare, quanto hai già versato e il saldo che resterà sul conto delle tasse dopo quei versamenti, se da oggi non accantoni più nulla. Un saldo in rosso è un versamento non coperto. In fondo, **Da Accantonare al Mese per Coprire le Scadenze** è la cifra minima da mettere via ogni mese perché il saldo basti sempre.

### L'avviso "Configurazione da completare"

Compare in cima quando manca un dato che falsa i conti: coefficiente ATECO, aliquota o quota fissa INPS, tasso legale dell'anno, oppure il regime fiscale dell'azienda non è RF19. Sistemato il punto, l'avviso sparisce.

## 5. Lo scadenziario delle tasse

### Generare le scadenze

Dalla dashboard premi **Genera Scadenze Fiscali**. Il modulo crea saldi e acconti stimati sulla base che hai scelto:

* saldo dell'imposta sostitutiva al 30 giugno dell'anno dopo, già al netto degli acconti versati per quell'anno;
* primo e secondo acconto, metà ciascuno, al 30 giugno e al 30 novembre;
* saldo e acconti INPS;
* se sei artigiano o commerciante, le quattro rate della quota fissa (16 maggio, 20 agosto, 16 novembre, 16 febbraio);
* il diritto camerale, se lo hai configurato.

> **Il saldo scala gli acconti.** Perché funzioni, gli acconti dell'anno devono esistere nello scadenziario: se inizi a usare il modulo quest'anno, inserisci a mano quelli versati l'anno scorso (tipo *Primo/Secondo Acconto*, anno di competenza quello precedente). Se hai pagato un acconto ricalcolato, scrivi l'importo vero in *Importo Versato*: il saldo ne tiene conto. Se hai versato più del dovuto, il credito riduce i prossimi acconti.

> **Parametri INPS per Anno** (*Forfettario → Configurazione → Parametri INPS per Anno*): registra aliquota, quota fissa e minimale di ogni anno, così rigenerare un anno passato non usa i valori di quello corrente.

Puoi rigenerare quando vuoi: **le scadenze che hai già segnato come pagate e quelle inserite a mano non vengono mai toccate**. Vengono ricalcolate solo le stime ancora aperte.

**Le date sono quelle vere.** Se il termine di legge cade di sabato, di domenica o in una festività nazionale, la scadenza è già spostata al primo giorno lavorativo; i versamenti dal 1° al 20 agosto sono al 20. Le feste del santo patrono non sono considerate.

### Consultare le scadenze

![Lo scadenziario con dati di esempio](../static/description/guide/scadenziario.png)

*Fatturazione → Forfettario → Scadenziario Tasse*

* Vista **elenco**: le scadute sono in rosso, le pagate in verde.
* Vista **calendario**: le scadenze mese per mese.
* Filtri rapidi: *Da Pagare*, *Scadute*, *Prossimi 90 Giorni*, *Anno Corrente*.
* Raggruppamenti: per anno di competenza, tipo, stato, mese di scadenza.

### Segnare una tassa come pagata

Dopo aver pagato l'F24:

1. apri la scadenza (o usa il pulsante ✓ direttamente in elenco);
2. premi **Segna come Pagata**;
3. se vuoi, compila *Riferimento F24* e collega la registrazione contabile.

Hai pagato solo una parte? Scrivi l'importo nel campo **Importo Versato**: il **Residuo** si aggiorna da solo e la scadenza resta aperta per la differenza.

### Chiudere una scadenza dal movimento in banca

Se l'F24 è già uscito dal conto ed è registrato in contabilità, non riscrivere i dati a mano: apri la scadenza e premi **Registra Versamento**. Il modulo ti propone le uscite di banca e cassa che possono corrispondere — importo giusto, data vicina alla scadenza, movimento non già usato per un'altra tassa — e con un clic collega tutto.

Se hai pagato solo una parte, indica l'importo: la scadenza resta aperta per il residuo.

### Registrare l'F24 pagato dal conto delle tasse

Se non importi l'estratto conto, il saldo del conto in Odoo non sa che hai pagato. In **Registra Versamento** lascia la spunta **Registra l'Uscita in Contabilità**, scegli da quale conto hai pagato (di norma il salvadanaio) e il **Conto Imposte e Contributi** da usare come contropartita: quale sia lo dice il commercialista, e dopo la prima volta viene riproposto. Alla conferma la scadenza si chiude e il saldo del conto scende dell'importo versato.

**Segna come Pagata** resta la via veloce: chiude la scadenza ma non tocca i conti.

### Archiviare gli F24

*Fatturazione → Forfettario → F24 Versati*

Un F24 paga spesso più scadenze insieme. Crea una riga per ogni F24: data, importo, protocollo, poi carica **delega e quietanza** e in **Scadenze coperte** aggiungi le scadenze che quell'F24 ha pagato. *Differenza* a zero vuol dire che l'F24 è spiegato per intero. Sulla scadenza il campo **F24** riporta al documento.

Se preferisci, puoi anche allegare la quietanza direttamente alla singola scadenza con la graffetta. In entrambi i casi i file finiscono nella cartella `F24` del pacchetto per il commercialista.

### Chiudere più scadenze dall'estratto conto

![Abbinamento degli addebiti F24](../static/description/guide/abbina-banca.png)

Un F24 esce dal conto come un addebito solo, anche se dentro ci sono saldo, acconto e contributi. *Fatturazione → Forfettario → Strumenti → Abbina Versamenti alla Banca*: incolla gli addebiti F24 dell'estratto conto, uno per riga, nella forma `data; importo; descrizione` (vanno bene anche le righe copiate da un foglio di calcolo).

1. Premi **Anteprima**: per ogni addebito il modulo cerca, fra le scadenze aperte, il gruppo la cui somma coincide al centesimo.
2. Controlla gli abbinamenti. Gli addebiti senza corrispondenza restano elencati a parte: di solito c'è dentro un ravvedimento o un interesse che non hai ancora inserito.
3. Premi **Applica**: le scadenze abbinate diventano pagate, con la data vera dell'addebito e la sua descrizione come riferimento.

### Importare i movimenti della banca

*Fatturazione → Forfettario → Strumenti → Importa Movimenti Bancari*

![Controllo dei movimenti prima dell'importazione](../static/description/guide/importa-movimenti.png)

Scarica dal sito della banca l'elenco dei movimenti in Excel o CSV e caricalo così com'è: le righe di intestazione sopra la tabella non danno fastidio. **Controlla** mostra cosa verrebbe importato senza scrivere nulla; **Importa** registra i movimenti nel conto. Puoi ricaricare lo stesso periodo: quelli già presenti vengono saltati, compresi i giroconti verso il salvadanaio e gli F24 che avevi già registrato a mano.

Dopo l'importazione il saldo del conto in Odoo è quello della banca e *Abbina Versamenti alla Banca* trova gli F24 da solo. L'importazione non collega gli incassi alle fatture: per quello continua a registrare il pagamento sulla fattura.

### Pagare a rate saldo e primo acconto

![Piano di rateazione](../static/description/guide/rateizza.png)

Il versamento di giugno si può dividere in rate mensili. Apri la scadenza (o selezionane più d'una dall'elenco, se hanno la stessa data) e premi **Rateizza**: scegli il numero di rate e guarda il piano.

* La prima rata resta alla scadenza, le altre cadono il 16 di ogni mese (il 20 ad agosto), l'ultima entro il 16 dicembre.
* Ogni rata dopo la prima paga un interesse del 4% annuo: 0,18% a luglio, 0,51% ad agosto e così via. Il modulo crea una scadenza per ogni rata e una per i relativi interessi.
* Si rateizzano solo saldo e primo acconto, di imposta sostitutiva e INPS, e solo se non hai ancora versato nulla.

Le rate non vengono più toccate dalla rigenerazione dello scadenziario.

### Se hai pagato in ritardo: il ravvedimento

![Calcolo del ravvedimento](../static/description/guide/ravvedimento.png)

Su una scadenza di imposta pagata (o da pagare) dopo il termine, premi **Ravvedimento**. Indica quando hai versato o verserai: il modulo calcola la **sanzione ridotta**, che cresce col ritardo, e gli **interessi legali** al tasso di ciascun anno, e ti mostra i codici tributo da usare nell'F24.

| Ritardo | Sanzione ridotta |
|---|---|
| fino a 14 giorni | 0,0833% per ogni giorno |
| da 15 a 30 giorni | 1,25% |
| da 31 a 90 giorni | 1,39% |
| oltre, entro il 31 ottobre dell'anno dopo | 3,125% |
| ancora oltre | 3,57% |

**Crea Scadenza** aggiunge allo scadenziario una riga *Ravvedimento* con sanzione e interessi, da versare insieme all'imposta. Gli importi sono modificabili prima di confermare: il commercialista può avere ragioni per un calcolo diverso (proroghe, maggiorazioni).

> Il ravvedimento **non vale per i contributi INPS**: lì sanzioni e interessi li calcola l'istituto. Le percentuali della tabella valgono per le scadenze dal 1° settembre 2024; per quelle precedenti il modulo applica le vecchie misure.

Il tasso di interesse legale cambia ogni anno con un decreto di dicembre. Lo aggiorni tu in *Fatturazione → Forfettario → Configurazione → Tassi di Interesse Legale*; finché manca la riga dell'anno il Salvadanaio te lo ricorda e il calcolo usa l'ultimo tasso noto.

### Il bollo sulle fatture elettroniche

Quando generi le scadenze dalla dashboard, il modulo conta i bolli da 2 € dichiarati nelle fatture dell'anno e crea i versamenti trimestrali: 31 maggio, 30 settembre, 30 novembre e fine febbraio dell'anno dopo. Sotto i 5.000 € — cioè sempre, per un forfettario — i primi tre trimestri si versano insieme il 30 novembre, come permette la norma.

L'importo definitivo è quello che l'Agenzia delle Entrate pubblica nel portale *Fatture e Corrispettivi*: se differisce, correggi la scadenza.

### I promemoria

Non serve ricordarsi di aprire la dashboard: 15 e 5 giorni prima di ogni scadenza (e il giorno dopo, se non l'hai pagata) ti arriva un'**attività** in Odoo. La trovi nel campanello in alto e sulla scadenza stessa.

Il responsabile è indicato sulla scadenza: cambialo se gli avvisi devono andare a qualcun altro. Se sposti la data, il ciclo di avvisi riparte sulla nuova data.

### Aggiungere una scadenza a mano

Ti serve per tributi non previsti dal modulo (INAIL, imposte locali): **Nuovo**, tipo *Altro*, e inserisci descrizione, data e importo. Le scadenze manuali entrano nei totali della dashboard esattamente come le altre.

---

## 6. Il simulatore: "e se incasso di più?"

*Fatturazione → Forfettario → Strumenti → Simulatore Fiscale* (o il pulsante **Simulatore** in dashboard)

Ti serve quando un cliente ti propone un lavoro a novembre e non sai se conviene incassarlo subito o a gennaio.

1. Scegli l'anno e il punto di partenza (di solito *Incassato + previsioni*).
2. Scrivi quanto incasseresti in più entro il 31 dicembre.
3. Leggi il risultato.

Le due righe che contano:

* **Netto in Più** — quanto ti resta davvero in tasca di quell'incasso extra.
* **Prelievo sull'Incasso Extra (%)** — quanta parte se ne va in tasse e contributi.

Se lo scenario ti porta oltre gli 85.000 € (o i 100.000 €) compare un avviso: incassare a gennaio anziché a dicembre può valere molto più del lavoro stesso.

### Al contrario: quanto devo incassare?

![Il simulatore](../static/description/guide/simulatore.png)

Più in basso scrivi il **Netto Desiderato nell'Anno**: il simulatore ti dice quanto devi incassare per averlo in tasca dopo imposta e contributi, e quanto ti manca rispetto al punto di partenza. Se per arrivarci servono più di 85.000 € te lo segnala.

Il simulatore non salva né modifica nulla: è un foglio di calcolo usa e getta.

---

## 7. I requisiti che non c'entrano con il fatturato

*Fatturazione → Forfettario → Analisi e Fine Anno → Requisiti Regime*

Dal forfettario si esce anche restando sotto gli 85.000 €:

* se hai **più di 30.000 € di redditi da lavoro dipendente o pensione** (non conta se il rapporto di lavoro è cessato nell'anno);
* se hai speso **più di 20.000 € lordi per personale e collaboratori**.

Odoo non può conoscere il tuo CUD: questi importi li scrivi tu, una scheda per anno. Se superi un limite, la dashboard te lo segnala in rosso e sai già che dall'anno prossimo cambia tutto.

Se la scheda dell'anno non esiste, la dashboard te lo dice e con un pulsante la crei.

---

## 8. L'aliquota al 5% non dura per sempre

Se hai compilato la *Data Inizio Attività*, la dashboard ti avvisa:

* nell'**ultimo anno agevolato**, che dall'anno dopo passi al 15%;
* se l'agevolazione è **già scaduta** ma nelle impostazioni c'è ancora il 5% — in quel caso tutte le stime sono più basse del vero, e vanno corrette subito.

---

## 9. Se compri servizi dall'estero (la trappola più cara)

AWS, Google, Adobe, un consulente in Germania: quando compri un **servizio da un fornitore estero**, l'IVA la devi tu, in Italia. Si chiama *reverse charge*: integri la fattura, versi l'IVA con F24 **entro il 16 del mese successivo** e — dato che sei forfettario — non la puoi detrarre. È un costo pieno, e chi se ne dimentica prende la sanzione.

**Come si attiva.** In *Impostazioni → Regime Forfettario* spunta **Reverse Charge Acquisti Esteri**. Sotto puoi cambiare l'aliquota proposta (di serie 22%).

**Cosa devi fare tu.** Assicurati che sui contatti dei fornitori esteri sia compilato il **paese**: è da lì che il modulo capisce tutto. Poi registra le fatture come sempre.

Su ogni fattura fornitore, nella scheda *Altre informazioni*, trovi il riquadro **IVA Acquisti Esteri**:

| Campo | Cosa fa |
|---|---|
| Area Fornitore | Italia / UE / Extra-UE, ricavata dal paese del contatto |
| Oggetto dell'Acquisto | *Servizi* o *Beni* — proposto Servizi, cambialo se compri merce |
| Soggetta a Reverse Charge | L'interruttore vero: se acceso, l'IVA finisce nella scadenza del mese |
| Aliquota, Imponibile, IVA da Versare | Il conto, con l'imponibile già convertito in euro se la fattura è in valuta |

**Sui beni la spunta non si accende da sola**, ed è voluto: per i beni comprati in UE l'IVA resta al paese di origine finché non superi **10.000 € l'anno** di acquisti; per quelli extra-UE si paga in dogana. La dashboard tiene il conto del cumulato e ti avvisa quando la soglia si avvicina — a quel punto accendi tu la spunta sulle fatture interessate.

**Le scadenze.** Il modulo crea una scadenza al mese, con dentro tutte le fatture estere di quel mese, e la mette al 16 del mese successivo. La trovi nello Scadenziario insieme alle altre tasse (filtro *IVA Reverse Charge*), con i soliti promemoria. Aprendola vedi la scheda *Fatture Integrate* con l'elenco di cosa la compone.

Si aggiorna da sola ogni giorno man mano che registri fatture. Rigenerare lo scadenziario delle imposte non tocca le scadenze IVA, e viceversa.

**Se la fattura ha aliquote diverse.** Capita con documenti misti. L'aliquota che imposti sulla fattura scende su tutte le righe; se una riga fa storia a sé, apri la scheda *Righe fattura*, attiva la colonna **Aliquota IVA da Integrare** (dal menù delle colonne, in alto a destra della tabella) e correggi solo quella riga. Il totale è sempre la somma delle righe.

**Il documento di integrazione.** Sulla fattura registrata compare il pulsante **Documento di Integrazione**: crea il documento con il tipo giusto — TD17 per i servizi, TD18 per i beni comprati in UE, TD19 per i beni già in Italia — numerato e stampabile. Li ritrovi tutti in *Fatturazione → Forfettario → Strumenti → Documenti di Integrazione*.

> Il modulo prepara il documento con i dati corretti e ti ricorda di pagare. **Non lo trasmette allo SdI e non compila l'F24**: l'invio telematico lo fai con il tuo software di fatturazione elettronica, o lo fa il commercialista. Un documento stampato non è un documento inviato.

---

## 10. Il conto salvadanaio (smetti di guardare il saldo sbagliato)

Finché le tasse vivono sullo stesso conto della spesa, il saldo che vedi non è tuo: una parte è già dello Stato.

Indica in configurazione un **Conto Salvadanaio Fiscale** — un conto o una carta separata. Da quel momento:

* la *Copertura Mancante* in dashboard confronta le tasse da versare con **quel** saldo, non con tutta la liquidità;
* compare il pulsante **Accantona sul Salvadanaio**, che prepara il giroconto della quota mensile;
* ogni fattura di vendita mostra, nella scheda *Altre informazioni*, **Da Accantonare per questa Fattura** — il compenso per la quota di imposta e contributi stimata sull'anno — e il pulsante per accantonare proprio quella cifra quando la incassi.

Per crearlo: apri un conto separato in banca, poi in Odoo *Fatturazione → Configurazione → Registri → Nuovo* di tipo **Banca**, e infine apri il Salvadanaio e premi **Imposta il Conto Salvadanaio** nel riquadro *Il Conto delle Tasse*: scegli il registro (puoi anche crearlo lì, con *Crea e modifica*) e, se sul conto ci sono già dei soldi, indica quanti e da quale conto sono arrivati: viene preparato il giroconto in bozza. Basta il permesso di amministratore della fatturazione; in alternativa un amministratore di sistema può sceglierlo in *Impostazioni → Regime Forfettario (Italia) → Conto Salvadanaio Fiscale*.

In cima al Salvadanaio trovi sempre due riquadri: **Il Conto delle Tasse** (conto, saldo, tasse ancora da versare, copertura mancante, pulsante per accantonare) e **Prossimo Versamento** (data e importo della prossima scadenza, con i pulsanti per lo scadenziario e per abbinare i versamenti alla banca).

La quota mensile in dashboard (**Da Accantonare al Mese**) è già al netto di quanto hai versato per l'anno: rate fisse INPS e acconti pagati non vanno messi da parte due volte.

Il giroconto viene creato **in bozza**: Odoo non muove soldi al posto tuo. Fai il bonifico, poi conferma la registrazione. Se lo confermi senza aver spostato niente, la contabilità dice una cosa e la banca un'altra.

---

### Il promemoria all'incasso

Con il conto salvadanaio impostato, quando una fattura risulta incassata compare un'attività «Accantona sul salvadanaio» con la cifra da spostare. Fai il bonifico, premi **Accantona** sulla fattura e chiudi l'attività. Se preferisci accantonare una volta al mese, spegni *Promemoria di Accantonamento* nelle Impostazioni.

## 11. Andamento e quadro annuale

**Andamento Entrate e Uscite** (*Fatturazione → Forfettario*) mette su un grafico, mese per mese, tutto: fatturato emesso, lavori da fatturare, scadenze fiscali e fatture fornitore. Entrate sopra la linea, uscite sotto. Serve a vedere i mesi vuoti prima di viverli.

**Cumulato verso gli 85.000 €** — dalla dashboard, accanto alle barre di progresso: la curva di quanto hai fatturato dall'inizio dell'anno e quanto ti separa dalla soglia. Conta il solo fatturato emesso, e riparte da zero ogni gennaio.

**Quadro Fiscale Annuale** produce il PDF da mandare al commercialista a gennaio: incassato dell'anno, elenco delle fatture con quanto hai incassato di ciascuna, imposte e contributi stimati, versamenti fatti, residui. Un documento al posto di tre esportazioni.

In fondo trovi il **prospetto per la dichiarazione**: gli stessi numeri disposti come nel quadro LM (compensi, reddito lordo, contributi versati, reddito netto, imposta, acconti, debito o credito) e, per artigiani e commercianti, come nel quadro RR. Serve a confrontare a colpo d'occhio la dichiarazione che ti prepara lo studio. Qui i contributi dedotti sono sempre quelli **versati** nell'anno, come vuole la dichiarazione.

**Scarica Pacchetto (zip)**, nella stessa finestra, mette insieme tutto quello che lo studio ti chiede a inizio anno: il Quadro Fiscale, gli allegati delle fatture emesse e ricevute (PDF e XML) e tre elenchi in CSV — fatture emesse, fatture fornitori, versamenti.

---

## 12. Due impostazioni che cambiano i numeri

Sono le uniche due voci di configurazione che possono farti vedere cifre diverse da un giorno all'altro. Vale la pena capirle una volta sola.

**Criterio di Cassa** — come si decide in che anno cade un incasso.

| Impostazione | Cosa fa |
|---|---|
| *Incasso effettivo* (consigliata) | Guarda quando il denaro è arrivato davvero, dalle riconciliazioni bancarie. Una fattura di dicembre incassata a gennaio è reddito dell'anno nuovo, come vuole la legge |
| *Data documento* | Guarda la data della fattura, purché risulti pagata. Più rapido, meno preciso |

Con il criterio corretto serve che i pagamenti siano **riconciliati** in Odoo: un bonifico arrivato ma non abbinato alla fattura, per il modulo non è ancora incassato.

**Deduzione Contributi** — quali contributi si scalano dall'imponibile.

| Impostazione | Cosa fa |
|---|---|
| *Maturato* (consigliata) | Deduce i contributi dell'anno, anche se non li hai ancora versati. Stima l'imposta per difetto: prudente per accantonare |
| *Versato* | Deduce solo le scadenze INPS che hai segnato come pagate. È il criterio della dichiarazione |

**Ripartizione Acconti d'Imposta** — come si divide l'acconto dell'imposta sostitutiva fra giugno e novembre.

| Impostazione | Cosa fa |
|---|---|
| *Due rate uguali* (default) | 50% al 30 giugno e 50% al 30 novembre: è la regola di forfettari e soggetti ISA |
| *40% e 60%* | 40% al 30 giugno e 60% al 30 novembre |

Il totale è lo stesso: scegli quella che usa il tuo commercialista, così gli importi coincidono con i suoi F24. Dopo il cambio rigenera le scadenze: quelle già pagate non si toccano.

Qualunque cosa scegli, la dashboard mostra **entrambi** i risultati e la differenza: sono due letture dello stesso anno.

> Cambiare queste impostazioni sposta anche i numeri degli anni già chiusi. Non farlo a metà dichiarazione.

---

## 13. La routine consigliata

**Ogni settimana** — registra i nuovi lavori acquisiti in *Lavori da Fatturare* e fattura quelli conclusi.

**Ogni mese** — apri il Salvadanaio, leggi *Da Accantonare al Mese* e sposta quella cifra su un conto dedicato. Controlla che non ci siano scadenze in rosso. Se compri servizi esteri, entro il 16 versa l'IVA del mese prima.

**A giugno e a novembre** — controlla le scadenze in arrivo, verifica gli importi con il commercialista, paga e segna come pagate.

**A gennaio** — aggiorna aliquote e minimali in configurazione, rigenera le scadenze dell'anno appena chiuso con i dati definitivi e stampa il **Quadro Fiscale Annuale** per il commercialista.

---

## 14. Domande frequenti

**Gli importi sono quelli esatti che pagherò?**
No: sono stime prudenziali basate sui parametri che hai inserito. Il conteggio definitivo lo fa il commercialista in dichiarazione. Servono per non farti trovare senza liquidità.

**Perché le tasse del 2026 compaiono nella dashboard del 2027?**
Perché la dashboard ragiona per cassa: mostra i pagamenti che farai in quell'anno. Il campo *Anno di competenza* sulla scadenza indica invece l'anno d'imposta a cui si riferiscono.

**Ho rigenerato le scadenze: perdo i pagamenti registrati?**
No. La rigenerazione cancella solo le stime automatiche ancora aperte. Pagate, annullate e manuali restano.

**Il fatturato non corrisponde a quello che vedo in contabilità.**
Il modulo conta solo le fatture **incassate** dell'anno ed esclude la marca da bollo, che non è un compenso. Il totale contabile invece comprende anche le fatture ancora aperte.

**Ho superato gli 85.000 €. Cosa succede?**
Compare un avviso rosso in dashboard. Tra 85.000 e 100.000 € esci dal regime dall'anno successivo; superati i 100.000 € l'uscita è immediata. Parlane subito con il commercialista.

**Un lavoro previsto è saltato.**
Aprilo e premi **Annulla**: esce da tutte le previsioni ma resta nello storico.

**Posso usarlo con più aziende?**
Sì. Ogni azienda ha configurazione, scadenze e lavori separati.

**La rivalsa INPS 4% aumenta le mie tasse?**
Sì: è compenso a tutti gli effetti e fa reddito. Il modulo la include nel calcolo. È il bollo, invece, a restarne fuori.

**Non ricevo i promemoria delle scadenze.**
Controlla i giorni di preavviso in configurazione (0 disattiva l'avviso), che la scadenza sia in stato *Da Pagare* e che il campo Responsabile sia quello giusto.

**Pago l'IVA sui servizi esteri e poi la recupero?**
No. Il forfettario la versa e basta: non è detraibile. Mettila in conto come costo quando valuti un fornitore estero.

**Il documento di integrazione l'ho stampato: è a posto?**
No. Stamparlo serve ad avere i dati giusti sotto mano; l'integrazione va comunque **trasmessa** con il tuo software di fatturazione elettronica. Il modulo non invia nulla allo SdI.

**Ho una fattura estera vecchia: entra nel conteggio?**
Sì, appena la registri il modulo la aggancia al mese della sua data documento e ricalcola quella scadenza — anche se il mese è già passato.

**Il fatturato non coincide con il totale delle fatture emesse nell'anno.**
Il criterio predefinito è l'incasso effettivo: le fatture si contano nell'anno in cui sono state riscosse, non in quello di emissione. È il comportamento corretto. Se ti serve il vecchio conteggio, in configurazione scegli *Data documento*.

**Ho incassato ma il modulo dice di no.**
Il pagamento è stato **riconciliato** con la fattura? Finché resta un movimento bancario non abbinato, per il modulo il denaro non è arrivato.

**Una fattura di un fornitore mostra un avviso sulla ritenuta.**
Il fornitore ha esposto una ritenuta d'acconto, come farebbe con un cliente sostituto d'imposta. Tu non lo sei: non trattenere nulla, paga il totale del documento e chiedigli una fattura corretta.

**Applico la riduzione INPS del 35%: devo fare altro?**
Sì: la riduzione va chiesta all'INPS, non basta spuntarla nelle impostazioni. Annota la data della domanda nel campo sotto la spunta.

**Gli acconti mi sembrano troppo alti.**
Sono calcolati sull'imposta dell'anno (metodo storico). Se il prossimo anno prevedi di incassare meno, inserisci i lavori previsti, passa al metodo previsionale in dashboard e rigenera. Attenzione: se poi incassi più del previsto, il minor versamento è sanzionabile.

**Il pulsante Accantona non c'è.**
Manca il conto salvadanaio in configurazione: senza un conto dedicato non c'è dove accantonare.

---

**Che versione ho?** *Fatturazione → Forfettario → Versione e Novità* mostra la versione installata e l'elenco delle novità.

## 15. Se qualcosa non torna

| Sintomo | Verifica |
|---|---|
| Il bollo non viene aggiunto | Il flag *Regime Forfettario* è attivo? L'imponibile supera 77,47 €? È installato il modulo OCA del bollo (`l10n_it_account_stamp`)? In quel caso il bollo lo gestisce lui e va configurato lì |
| Il fatturato risulta a zero | Le fatture sono confermate e registrate come pagate? La data documento cade nell'anno selezionato? |
| L'INPS sembra troppo alta o troppo bassa | Controlla aliquota, quota fissa, minimale e riduzione 35% in configurazione |
| Non vedo il menu Forfettario | Serve un utente con diritti di contabilità |
| La liquidità è zero | I registri banca e cassa hanno un conto predefinito impostato? |
| Le scadenze non si generano | Con imposta e contributi stimati a zero non c'è nulla da generare: verifica il fatturato dell'anno |
| La riga rivalsa non compare | Il flag è attivo? La cassa è *Gestione Separata*? La rivalsa non si applica ad artigiani e commercianti |
| Nessun avviso sulla soglia | L'avviso parte dal 90% degli 85.000 €, contando solo le fatture registrate dell'anno |
| Nessun promemoria | Verifica i giorni di preavviso, lo stato della scadenza e il responsabile |
| Il riquadro IVA acquisti esteri non compare | La funzione va attivata in configurazione; il riquadro si vede solo sulle fatture **fornitore** |
| Una fattura estera non genera IVA | Il contatto del fornitore ha il paese compilato? L'acquisto è classificato come *Servizi*? Sui beni la spunta va accesa a mano |
| L'IVA calcolata è più bassa del previsto | Controlla l'aliquota sul documento: quella proposta è il 22%. Se la fattura ha righe ad aliquote diverse, controlla riga per riga |
| Il pulsante Documento di Integrazione non c'è | La fattura dev'essere **registrata** e con il reverse charge attivo |
| Registra Versamento non propone nulla | Il movimento bancario è registrato e confermato? La data è entro 45 giorni dalla scadenza? È un'uscita e non un'entrata? Non è già collegato a un'altra scadenza? |
| Il fatturato non torna con l'anno scorso | Il criterio di cassa è cambiato? Con l'incasso effettivo le fatture si spostano nell'anno di riscossione |
| I contributi versati risultano zero | Le scadenze INPS pagate vanno segnate come *Pagata*, con la data di versamento |
| Il grafico Andamento è vuoto | Non ci sono fatture, lavori previsti o scadenze nell'anno filtrato: prova a togliere il filtro *Anno Corrente* |
| Il giroconto di accantonamento non sposta i soldi | È in bozza di proposito. Vanno confermati a mano, dopo il bonifico |

---

*Modulo sviluppato da [MindContact](https://www.mindcontact.net). Le stime prodotte non sostituiscono la consulenza fiscale.*
