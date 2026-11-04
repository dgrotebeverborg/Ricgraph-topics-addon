# Lokale harvest voor 2026 — UU

Uitvoering op 4 november 2026, op expliciet verzoek van de gebruiker.
Doeldatabase: bestaande lokale Ricgraph 3.5, Neo4j op 7687.
Beide opdrachten gebruiken `--empty_ricgraph no --organization UU
--year_first 2026 --year_last 2026`. De database wordt aangevuld, niet leeggemaakt.

## Uitvoer en reproduceerbaarheid

Alle bestanden staan privé onder `.runtime/harvest-2026/`, met aparte `pure/` en
`openalex/`-mappen, `harvest.log` en `receipt.json` per bron. Scripts zijn afgeleid
van de geïnstalleerde Ricgraph 3.5-harvesters. SHA256-hashes van origineel en
uitvoeringskopie staan in `script-provenance.json`. De geïnstalleerde harvesters
en ini zijn niet gewijzigd.

Pure is beperkt tot research outputs voor 2026. De endpoints voor de volledige
personen-/organisatiedirectory, datasets en persmedia zijn voor deze topicsgerichte
run uitgeschakeld in de lokale uitvoeringskopie. De normale koppelingen met auteurs
die de research-outputparser maakt worden wel bijgewerkt. Er zijn geen projecten
geharvest. Pure READ API-toegang is vooraf gecontroleerd (HTTP200).

De eerste OpenAlex-poging liep vast op HTTP401 bij cursorpaginering zonder API-key.
Na het invullen van de sleutel door de gebruiker zijn pagina 1 én pagina 2 opnieuw
gecontroleerd (beide HTTP200). Vervolgens zijn alle 8.785 OpenAlex-records opgehaald.
De database-import is afgerond met exitcode 0; de eerdere foutreceipt blijft bewaard als
`openalex/receipt-before-key.json`. De API-sleutel wordt uit de nieuwe logregels
verwijderd voordat ze naar `openalex/harvest.log` worden geschreven.

## Eindstatus na toevoegen van de API-sleutel

Pure heeft 6.684 records opgehaald. De abstractexport bevat 5.018 regels:
4.774 DOI-regels en 244 Pure-ID-regels. De add-on accepteert na validatie 4.765
unieke DOI-abstracts: 251 overgeslagen regels, twee identieke duplicaten en één
conflicterende DOI (twee rijen), `10.1093/jncimonographs/lgag003`.
De 251 overgeslagen regels bestaan uit 244 Pure-ID-records zonder DOI, vier lege
abstracts na HTML-normalisatie, twee conflicterende rijen en één ongeldige DOI.
De volledige Pure research-outputimport is afgerond met exitcode 0, inclusief
de normale auteur-/organisatiekoppelingen van deze parser. Ook OpenAlex is volledig
geïmporteerd: exitcode 0 om 11:25 op 4 november 2026. De eindcontrole geeft
`ready_for_topics`: alle 9.131 geselecteerde DOI’s bestaan precies eenmaal in de
database; er zijn geen ontbrekende of ambigue targets. De cache-/broncontroles
na de harvest slagen met nul LLM-aanroepen.

## Gecombineerde abstractinvoer

De Pure-export bevat 5.018 regels, OpenAlex 7.186: samen 12.204 invoerregels.
Na bronkeuze en validatie blijven **9.131 unieke publicaties** over:

- 4.761 gebruiken Pure.
- 4.370 gebruiken OpenAlex als aanvulling.
- 2.807 lagere-prioriteitsrecords worden verdrongen door Pure.
- Twee identieke duplicaten worden samengevoegd.
- 264 regels worden overgeslagen: 244 zonder DOI-identiteit, vier lege abstracts,
  één ongeldige DOI en vijftien rijen bij vijf conflicterende DOI's.

Conflicterende DOI's worden uit alle bronnen uitgesloten, ook als het conflict
alleen in OpenAlex zit: `10.1016/j.jcrc.2026.155558`, `10.1029/2026gl122545`,
`10.1063/5.0328844`, `10.1093/jncimonographs/lgag003` en
`10.1109/lsp.2026.3706072`. Daardoor is de Pure-selectie in de gecombineerde batch
vier kleiner dan in de Pure-only validatie. Alle details staan in het private
`combined-input-validation.json`; checksums van de CSV's in `abstract-file-checksums.json`.

## Softwareverificatie

154 tests geslaagd inclusief de opt-in tests tegen de aparte testdatabase op 7695.
Nieuwe tests dekken bronprioriteit, HTML-normalisatie, conflicten, gecombineerde
invoerpadbescherming, bronvaste verwerking en transactionele provenance.
Zie [aanpassing 9](changes/009-pure-openalex-input.md).

Het gecombineerde manifest is succesvol met `--dry-run` gevalideerd. Er is geen
volledige classificatie van duizenden publicaties gestart; de onderstaande echte
praktijkcontrole is beperkt tot enkele publicaties.

## Praktijkcontrole topicsprogramma

Twee werkelijk geharveste Pure-abstracts zijn met het lokale model geclassificeerd
en opgeslagen in de gewone lokale database (beide gelukt, geen fouten). Een
identieke herhaling sloeg beide over met nul LLM-aanroepen. De opgeslagen bron is
`pure` en alle eigen topicrelaties zijn aanwezig. Alle 4.765 geaccepteerde Pure-DOI's
hebben precies één corresponderende publicatienode in de lokale graph.

Een tweede praktijkcontrole gebruikte echte invoer uit beide harvests: een
Pure-abstract met een OpenAlex-tegenhanger en één OpenAlex-aanvulling. Pure won
de overlap; de OpenAlex-aanvulling kreeg negen topics. Herhalen gaf twee
ongewijzigde publicaties en nul LLM-aanroepen. Een daaropvolgende OpenAlex-only
controle gaf `source_protected=1`, `unchanged=1` en nul LLM-aanroepen. Beide
opgeslagen bronnen en topicrelaties zijn rechtstreeks in de graph geverifieerd.

De gezamenlijke invoer staat in `.runtime/harvest-2026/manifest.json` en de
configuratie wijst naar de gewone lokale database. Beide imports en de eindcontrole
zijn afgerond; deze invoer is klaar voor een topicsrun.

Startcommando voor de gezamenlijke invoer, vanuit de repository:

```bash
.runtime/addon-venv/bin/python -u -m ricgraph_topics.cli run \
  --config .runtime/harvest-2026/settings.toml \
  --input .runtime/harvest-2026/manifest.json \
  > .runtime/harvest-2026/topics-report.json \
  2> .runtime/harvest-2026/topics-progress.log
```

Voor alleen de afgeronde Pure-invoer kan het manifest worden vervangen door
`.runtime/harvest-2026/pure/manifest.json`. De twee gevalideerde DOI's worden bij
gebruik van dezelfde cache overgeslagen. De topics-Explorer op 3035 gebruikt nog de
testdatabase; de Explorer-hook op de gewone 3030 is hiermee niet uitgerold.

## Automatische eindcontrole

Na de OpenAlex-import voerde
`.runtime/harvest-2026/verify_after_harvest.py` automatisch de controle uit op
alle 9.131 DOI-targets, bronprovenance, aanwezige topicrelaties en cachehergebruik
zonder nieuwe modelaanroepen. De actuele status staat in
`.runtime/harvest-2026/completion.json`:

- `waiting_for_harvest`: import loopt nog.
- `checking_database`: import geslaagd, controles lopen.
- `ready_for_topics`: imports en controles geslaagd.
- `needs_target_review`: ontbrekende of ambigue DOI-targets moeten bekeken worden.
- `verification_failed`: controle niet geslaagd; details in het rapport/log.

De eindcontrole is op 4 november 2026 om 11:25 afgerond met `ready_for_topics`.
Zij heeft geen volledige topicsclassificatie gestart. De onderstaande nieuwe
beoordelingsrun van 100 artikelen is een afzonderlijke evaluatie.
