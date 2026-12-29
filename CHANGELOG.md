# Changelog

Tutte le modifiche rilevanti del modulo `l10n_it_forfettario` sono descritte in questo file.

Il formato segue [Keep a Changelog 1.1.0](https://keepachangelog.com/it/1.1.0/). La versione è quella del manifest, `<serie Odoo>.<x.y.z>`: la parte `x.y.z` segue il [Semantic Versioning 2.0.0](https://semver.org/lang/it/spec/v2.0.0.html).

## [Unreleased]

## [18.0.1.0.1] - 2026-12-29

Correzioni emerse dalla revisione di sicurezza del codice. Chi usa il modulo con una sola azienda e un solo utente è toccato solo dalla prima.

### Security

- **File CSV del pacchetto per il commercialista**: un nome di fornitore o un numero di fattura che inizia con `=`, `+`, `-` o `@` non viene più eseguito come formula quando il file si apre in un foglio di calcolo.
- **Più aziende nello stesso database**: la scheda *Requisiti Regime* e i *Documenti di Integrazione* sono ora visibili solo all'azienda a cui appartengono, come il resto dei dati fiscali.
- **Imposta il Conto Salvadanaio**: non si può più impostare il conto di un'azienda su cui non si lavora, né scegliere un registro di un'altra azienda.
- **F24 Versati**: l'archivio lega all'F24 solo i file caricati da chi lo sta compilando, non quelli in sospeso di altri utenti.
- **Importa Movimenti Bancari** e **Abbina Versamenti alla Banca**: file oltre 5 MB o 20.000 righe, e incollati oltre 200 addebiti, vengono rifiutati invece di impegnare il server.

### Changed

- **Registra Versamento**: il *Conto Imposte e Contributi* scelto viene ricordato per l'azienda la prima volta; dopo lo cambia solo un responsabile della contabilità.

## [18.0.1.0.0] - 2026-12-29

Prima versione pubblica. Le funzionalità del modulo:

### Added

- **F24 Versati** (*Fatturazione → Forfettario*): archivio degli F24 pagati con delega e quietanza allegate e le scadenze che ciascuno copre. I file, insieme a quelli allegati alle singole scadenze, entrano nella cartella `F24` del pacchetto zip per il commercialista.
- Pagina **Versione e Novità** (*Fatturazione → Forfettario*): versione installata, questo elenco delle novità e il link al repository, dentro Odoo.
- **Scadenze nei giorni lavorativi**: un termine che cade di sabato, di domenica o in una festività nazionale slitta al primo giorno lavorativo; i versamenti dal 1° al 20 agosto vanno al 20.
- **Pagare un F24 dal conto delle tasse**: *Registra Versamento* scrive anche l'uscita dal conto scelto, così saldo e copertura del salvadanaio restano veri. Il conto di contropartita si sceglie la prima volta e viene ricordato.
- **Calendario Versamenti** nel Salvadanaio: cosa esce mese per mese nell'anno solare, il saldo del conto dopo ogni versamento e quanto accantonare al mese per coprirli tutti.
- **Promemoria di accantonamento**: all'incasso di una fattura un'attività ricorda la quota da spostare sul conto delle tasse (disattivabile dalle Impostazioni).
- **Importa Movimenti Bancari**: carica l'elenco dei movimenti esportato dalla banca (Excel o CSV) per avere in Odoo il saldo vero del conto; i movimenti già presenti vengono saltati.
- **Avviso «Configurazione da completare»** nel Salvadanaio quando manca un dato che falsa i calcoli (coefficiente ATECO, parametri INPS, tasso legale dell'anno) o il regime fiscale dell'azienda non è RF19.
- **Tassi di Interesse Legale** aggiornabili da *Forfettario → Configurazione*, usati dal ravvedimento.
- Ogni azienda vede solo le proprie scadenze, previsioni e parametri; una scadenza con versamenti registrati non si può eliminare.
- Salvadanaio: in cima i riquadri *Il Conto delle Tasse* (conto, saldo, tasse da versare, copertura, *Accantona*) e *Prossimo Versamento*; pulsante *Imposta il Conto Salvadanaio*, che sceglie il conto e registra i soldi già presenti senza passare dalle Impostazioni di sistema; pulsante *Guida*.
- Menu *Forfettario* fra *Rendicontazione* e *Configurazione*, con le voci di tutti i giorni in alto e le altre raggruppate in *Strumenti*, *Analisi e Fine Anno* e *Configurazione*.
- Convivenza con il modulo OCA `l10n_it_account_stamp`: se è installato, il bollo in fattura lo gestisce lui e questo modulo si fa da parte, continuando a escludere il bollo dal compenso e a generare le scadenze trimestrali.
- **Avvertenza in evidenza**: il modulo non sostituisce il commercialista e per la dichiarazione valgono solo i suoi dati; il riquadro compare in testa alla guida dentro Odoo, al PDF del Quadro Fiscale Annuale e ai documenti.
- **Configurazione fiscale**: coefficiente di redditività ATECO, imposta sostitutiva al 5% o al 15%, gestione INPS (Gestione Separata oppure Artigiani e Commercianti con minimale, eccedenza e riduzione del 35%), diritto camerale.
- **Fatturazione automatica**: rivalsa INPS 4% per la Gestione Separata, marca da bollo da 2 € sopra 77,47 €, dicitura di legge nelle note, natura IVA N2.2, compenso forfettario al netto del bollo su ogni fattura, avviso in bozza quando il fatturato si avvicina agli 85.000 € o supera 85.000 / 100.000 €.
- **Dashboard «Salvadanaio Forfettario»**: situazione a oggi sull'incassato, previsione di fine anno con la quota mensile da accantonare, doppia barra verso gli 85.000 €, copertura delle tasse rispetto alla liquidità, scelta tra solo incassato e incassato più previsioni.
- **Scadenziario tasse**: saldi e acconti dell'imposta sostitutiva, contributi INPS (Gestione Separata o quattro rate più eccedenza per Artigiani e Commercianti) e diritto camerale generati dalla dashboard; scadenze pagate o inserite a mano mai sovrascritte; promemoria prima della scadenza e in ritardo; viste elenco e calendario, versamenti parziali.
- **Lavori da fatturare**: entrate previste con probabilità e data di incasso, pulsante *Crea Fattura* che genera la bozza e collega il lavoro senza doppi conteggi.
- **Simulatore «cosa succede se»**: tasse, netto, prelievo effettivo sull'incasso extra e margine sugli 85.000 € per un incasso ipotetico, senza salvare nulla.
- **Sorveglianza del regime**: scheda annuale dei requisiti di permanenza (redditi da lavoro dipendente, spese per il personale) e avvisi sulla scadenza dell'aliquota al 5%.
- **IVA sugli acquisti esteri (reverse charge)**: classificazione delle fatture fornitore per area e oggetto, IVA da integrare con aliquote per riga, scadenze mensili F24, soglia dei 10.000 € sugli acquisti intra-UE di beni, documento di integrazione TD17/TD18/TD19 in PDF con numerazione propria (non genera l'XML e non trasmette allo SdI).
- **Principio di cassa**: fatturato dell'anno ricavato dalle riconciliazioni bancarie, con incassi parziali per la quota riscossa; resta disponibile il criterio per data documento.
- **Conto Salvadanaio dedicato**: copertura delle tasse misurata sul registro di accantonamento e giroconto della quota mensile preparato in bozza.
- **Acconti storici o previsionali**, con l'avviso che versare meno del dovuto è sanzionabile.
- **Contributi maturati e versati**: deduzione secondo il criterio scelto, con entrambi i risultati e la differenza in dashboard.
- **Chiusura delle scadenze dai movimenti bancari**: la procedura *Registra Versamento* propone le uscite di banca compatibili e chiude la scadenza, anche parzialmente, senza creare pagamenti.
- **Andamento e quadro annuale**: grafico e pivot di entrate e uscite, cumulato del fatturato verso gli 85.000 € con il margine residuo, quadro fiscale annuale in PDF per il commercialista.
- Ravvedimento operoso: dal pulsante *Ravvedimento* su una scadenza d'imposta pagata in ritardo, sanzione ridotta secondo i giorni di ritardo e interessi legali al tasso di ciascun anno, con i codici tributo F24; il risultato diventa una scadenza a sé.
- Rateazione di saldo e primo acconto (*Rateizza*): da 2 a 7 rate mensili al 16, interessi del 4% annuo, una scadenza per rata e una per gli interessi.
- Scadenze dell'imposta di bollo sulle fatture elettroniche, generate insieme alle altre: versamenti trimestrali con l'accorpamento dei trimestri sotto 5.000 €.
- *Abbina Versamenti alla Banca*: incollando gli addebiti F24 dell'estratto conto, chiude le scadenze la cui somma coincide con ciascun addebito, con anteprima.
- Quadro Fiscale Annuale: prospetto per la dichiarazione (quadro LM, e RR per artigiani e commercianti) e pulsante *Scarica Pacchetto (zip)* con Quadro, allegati delle fatture emesse e ricevute ed elenchi CSV.
- Simulatore: dal netto desiderato all'incasso necessario.
- Fattura di vendita: quota da accantonare per quella fattura e pulsante per accantonarla sul salvadanaio.
- Fattura fornitore: avviso quando espone una ritenuta d'acconto, che il forfettario non deve operare.
- Impostazioni: data della domanda di riduzione INPS del 35%.
- Tipi di scadenza *Imposta di Bollo*, *Ravvedimento* e *Interessi di Rateazione*.
- Guida all'installazione (`doc/installazione.md`), scheda del modulo nell'elenco delle app, icona e modello delle traduzioni (`i18n/l10n_it_forfettario.pot`).
- Parametri INPS per Anno (*Forfettario → Configurazione → Parametri INPS per Anno*): aliquota, quota fissa e minimale di ogni anno; gli anni senza riga usano le Impostazioni.
- Salvadanaio: sotto il fatturato incassato la riga «di cui da Fatture di Anni Precedenti» mostra quanta parte viene da fatture datate prima e riscosse nell'anno (già compresa nel totale).
- Impostazione «Ripartizione Acconti d'Imposta»: due rate uguali (50% e 50%, default) oppure 40% a giugno e 60% a novembre, per far coincidere lo scadenziario con gli F24 del commercialista. Il totale degli acconti non cambia.
- Guida integrata in *Fatturazione → Forfettario → Guida*: sette schede (configurazione, fattura, lavori da fatturare, salvadanaio, scadenze, acquisti esteri, fine anno) più la routine consigliata, con i pulsanti che aprono le schermate descritte. Il testo segue la configurazione dell'azienda (bollo a carico proprio o del cliente, rivalsa, reverse charge, conto salvadanaio).
- Impostazione «Addebita il Bollo al Cliente»: spenta, il bollo oltre 77,47 € resta a carico tuo e viene solo dichiarato nella fattura elettronica (Dati Bollo), senza riga e senza cambiare il totale.
- Alla conferma, le fatture oltre soglia create senza passare dal form (import, ordini di vendita) ricevono comunque i Dati Bollo.
