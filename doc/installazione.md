# Guida all'installazione

Modulo: `l10n_it_forfettario` · Odoo 18.0

> [!WARNING]
> **Questo modulo non sostituisce il commercialista.** Imposte, contributi, scadenze, ravvedimenti e prospetti sono **stime** per organizzarsi e mettere da parte i soldi. Per la dichiarazione dei redditi e per i versamenti **valgono solo i dati del commercialista**: se un numero del modulo è diverso dal suo, ha ragione lui.

---

## 1. Requisiti

| Cosa | Dettaglio |
|---|---|
| Odoo | 18.0, Community o Enterprise |
| Moduli Odoo | `account`, `mail`, `l10n_it`, `l10n_it_edi` (inclusi in Odoo, installati in automatico come dipendenze) |
| Dipendenze Python | nessuna oltre a quelle di Odoo |
| Azienda | paese Italia, valuta EUR, piano dei conti italiano |
| Permessi | un utente amministratore per installare; per l'uso i permessi di contabilità (gruppo *Contabile* o superiore) |

Il modulo usa la localizzazione italiana standard di Odoo (`l10n_it`, `l10n_it_edi`), la stessa su cui si basano i moduli OCA `l10n-italy` della serie 18.0.

| Modulo OCA | Esito |
|---|---|
| `l10n_it_edi_extension` (con `l10n_it_account`, `partner_firstname`, `account_fiscal_year`, `account_tax_balance`, `date_range`) | Compatibile: la suite del modulo passa per intero |
| `l10n_it_account_stamp` | Compatibile, con una regola: **il bollo lo gestisce il modulo OCA**. Questo modulo non aggiunge la sua riga e non scrive i *Dati Bollo*; *Addebita il Bollo al Cliente* resta senza effetto. Configura il bollo OCA (prodotto bollo, imposte a cui si applica, soglia di 77,47 €). La riga di bollo OCA resta fuori dal compenso e le scadenze trimestrali del bollo usano i *Dati Bollo* calcolati da OCA |
| Altri moduli OCA | Non provati |

Per stampare il Quadro Fiscale Annuale e il documento di integrazione serve `wkhtmltopdf`, come per ogni report PDF di Odoo.

---

## 2. Installazione

### 2.1 Da sorgente

```bash
cd /percorso/dei/tuoi/addons
git clone -b 18.0 https://github.com/MindContact/l10n_it_forfettario.git
```

La cartella che contiene `l10n_it_forfettario` deve comparire in `addons_path` nel file di configurazione di Odoo:

```ini
[options]
addons_path = /usr/lib/python3/dist-packages/odoo/addons,/percorso/dei/tuoi/addons
```

Riavvia Odoo, poi:

1. attiva la modalità sviluppatore (*Impostazioni → Strumenti sviluppatore*);
2. *App → Aggiorna lista app*;
3. togli il filtro *App*, cerca **Italia - Regime Forfettario**, clic su **Attiva**.

Oppure da riga di comando:

```bash
odoo-bin -c /etc/odoo/odoo.conf -d <database> -i l10n_it_forfettario --stop-after-init
```

### 2.2 Con Docker

Con l'immagine ufficiale `odoo:18` gli addons aggiuntivi stanno in `/mnt/extra-addons`:

```yaml
services:
  odoo:
    image: odoo:18
    volumes:
      - ./addons:/mnt/extra-addons
```

```bash
git clone -b 18.0 https://github.com/MindContact/l10n_it_forfettario.git addons/l10n_it_forfettario
docker compose restart odoo
docker compose exec odoo odoo -c /etc/odoo/odoo.conf -d <database> -i l10n_it_forfettario --stop-after-init --no-http
docker compose restart odoo
```

### 2.3 Modulo companion per le vendite

Se usi gli ordini di vendita (`sale`), aggiungi anche [`l10n_it_forfettario_sale`](https://github.com/MindContact/l10n_it_forfettario_sale) nella stessa cartella degli addons: si installa da solo quando nel database sono presenti sia `sale` sia questo modulo, e trasforma gli ordini confermati in lavori da fatturare.

---

## 3. Prima configurazione

> I percorsi dei menu sono quelli di Odoo Community, dove l'app si chiama **Fatturazione**. Con Odoo Enterprise e l'app Contabilità installata, lo stesso menu si chiama *Contabilità*.

Le Impostazioni richiedono un utente amministratore: agli altri utenti il menu non compare.

*Fatturazione → Configurazione → Impostazioni → Regime Forfettario (Italia)*

Il minimo per avere numeri sensati:

1. attiva **Regime Forfettario**;
2. **Coefficiente ATECO** del tuo codice attività;
3. **Imposta Sostitutiva** 5% o 15%;
4. **Cassa INPS** con i suoi parametri (aliquota per la Gestione Separata; quota fissa e minimale per Artigiani e Commercianti);
5. **Data Inizio Attività**;
6. salva.

Poi:

* *Forfettario → Configurazione → Parametri INPS per Anno*: aliquota, quota fissa e minimale degli anni che ti interessano, dalla circolare INPS di ciascun anno;
* un registro di tipo *Banca* per il conto delle tasse, da indicare in *Conto Salvadanaio Fiscale* (facoltativo ma consigliato);
* *Forfettario → Salvadanaio Forfettario → Genera Scadenze Fiscali* per creare lo scadenziario dell'anno.

Tutte le opzioni, una per una: [Guida Utente §1](guida_utente.md). Dentro Odoo: *Fatturazione → Forfettario → Guida*.

### Verifica

* Una nuova fattura cliente in bozza riporta la dicitura di legge nelle note e, sopra 77,47 €, il bollo (riga da 2 € oppure soli Dati Bollo, secondo l'impostazione).
* *Forfettario → Salvadanaio Forfettario* mostra incassato, tasse stimate e netto.
* *Forfettario → Scadenziario Tasse* elenca le scadenze generate.

---

## 4. Database con dati già presenti

Il modulo si può installare su un database già in uso.

* Il fatturato per cassa si ricava dalle **riconciliazioni**: le fatture degli anni passati contano solo se i loro incassi sono registrati e riconciliati. In alternativa imposta *Criterio di Cassa* su *Data documento*.
* Le fatture confermate prima dell'installazione non ricevono a ritroso bollo, rivalsa o dicitura. Per le scadenze del bollo conta il campo *Dati Bollo* di ciascuna fattura: se manca sulle fatture storiche, l'importo generato per quei trimestri è sottostimato e va corretto a mano.
* Le scadenze già versate si inseriscono a mano nello scadenziario (o si generano e si chiudono con *Abbina Versamenti alla Banca*): la generazione automatica non riscrive mai una scadenza pagata o inserita a mano.

---

## 5. Aggiornamento

```bash
cd /percorso/dei/tuoi/addons/l10n_it_forfettario
git pull
odoo-bin -c /etc/odoo/odoo.conf -d <database> -u l10n_it_forfettario --stop-after-init
```

Poi riavvia Odoo. Fai un backup del database prima di ogni aggiornamento.

Le note da leggere prima di aggiornare, versione per versione, sono nel [CHANGELOG](../CHANGELOG.md).

---

## 6. Disinstallazione

*App → Italia - Regime Forfettario → Disinstalla.*

La disinstallazione elimina i dati del modulo: scadenze fiscali, lavori da fatturare, parametri INPS per anno, schede dei requisiti, documenti di integrazione e i campi aggiunti a fatture e azienda. Fatture, pagamenti e registrazioni contabili restano. Esporta prima ciò che ti serve (il *Pacchetto per il commercialista* del Quadro Fiscale Annuale raccoglie il grosso).

---

## 7. Problemi frequenti

| Sintomo | Causa probabile |
|---|---|
| Il modulo non compare tra le app | Cartella fuori da `addons_path`, lista app non aggiornata, oppure filtro *App* ancora attivo nella ricerca |
| Il menu *Forfettario* è vuoto o dà errore di accesso | Utente senza permessi di contabilità (gruppo *Contabile* o superiore) |
| Incassato a zero con fatture pagate | Incassi non riconciliati con le fatture (criterio *incasso effettivo*) |
| Nessuna riga bollo sopra 77,47 € | *Addebita il Bollo al Cliente* spento: il bollo è solo dichiarato nei Dati Bollo |
| INPS di un anno passato sbagliata | Manca la riga di quell'anno in *Parametri INPS per Anno*: vengono usati i valori correnti delle Impostazioni |
| Il PDF non si genera | `wkhtmltopdf` assente o non trovato da Odoo |

Altro: [issue su GitHub](https://github.com/MindContact/l10n_it_forfettario/issues).
