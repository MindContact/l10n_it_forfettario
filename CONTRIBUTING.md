# Contribuire

Segnalazioni e proposte sono benvenute.

## Segnalare un problema

Apri una [issue](https://github.com/MindContact/l10n_it_forfettario/issues) con:

* versione di Odoo e versione del modulo (dal manifest);
* cassa previdenziale configurata (Gestione Separata oppure Artigiani e Commercianti), aliquota dell'imposta sostitutiva, criterio di cassa;
* passi per riprodurre, risultato atteso e risultato ottenuto.

Usa dati inventati: niente nomi di clienti, partite IVA o importi reali.

Se il problema è una regola fiscale, cita la fonte (norma, circolare, istruzioni del modello): il modulo fa stime e ogni regola deve poter essere verificata.

## Proporre una modifica

1. Fai un fork e lavora su un ramo dedicato, partendo da `18.0` (il ramo porta il nome della serie Odoo).
2. Tieni la modifica piccola e con un solo scopo.
3. Aggiungi o aggiorna i test in `tests/`.
4. Aggiorna nella stessa modifica `README.md`, i documenti in `doc/` che descrivono il comportamento cambiato e la sezione `[Unreleased]` di `CHANGELOG.md`.
5. Apri una pull request verso `18.0` che spiega cosa cambia per chi usa il modulo.

Sul ramo `18.0` non si scrive direttamente: ogni modifica passa da una pull request, e la suite dei test gira da sola a ogni aggiornamento. La pull request si integra solo con i test verdi.

## Regole del codice

* Identificatori in inglese; commenti, testi dell'interfaccia e documentazione in italiano, come nel codice esistente. Stringhe utente sempre dentro `_()`.
* La formula fiscale vive in un solo punto: `res.company._l10n_it_forfettario_compute_taxes`. Dashboard, scadenziario, simulatore e report la richiamano, non la riscrivono.
* Costanti normative (soglie, aliquote, date) in testa al file, con il riferimento alla norma; nessun valore magico nel corpo dei metodi.
* Rivalsa INPS prima della marca da bollo: la rivalsa concorre al reddito, il bollo no.
* Le scadenze pagate o inserite a mano non vengono mai riscritte dalla generazione automatica.
* Ogni modello nuovo ha la sua riga in `security/ir.model.access.csv`.
* Messaggi di commit secondo [Conventional Commits](https://www.conventionalcommits.org/), in inglese.

## Test

```bash
odoo-bin -d <database_di_prova> -i l10n_it_forfettario --test-enable --test-tags /l10n_it_forfettario --stop-after-init
```

La suite deve chiudersi senza fallimenti né errori. I parametri fiscali dei test sono scelti perché ogni conto si possa rifare a mente: mantieni questa regola nei test nuovi.

## Versioni

La versione è `<serie Odoo>.<x.y.z>` e la parte `x.y.z` segue il Semantic Versioning. Manifest e `CHANGELOG.md` cambiano insieme, al rilascio: nelle pull request non toccare la versione.

## Licenza

I contributi sono rilasciati con la licenza del modulo, [LGPL-3](LICENSE).
