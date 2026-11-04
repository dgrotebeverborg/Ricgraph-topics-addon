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

De OpenAlex-ini bevat geen API-sleutel. Een anonieme eerste aanvraag voor UU/2026
slaagde (HTTP200, 8.785 resultaten), maar de eerste cursorvervolgpagina gaf HTTP401.
De API verklaart expliciet dat paginering voorbij de eerste pagina een gratis
API-sleutel vereist (<https://openalex.org/settings/api>). De anonieme download is
gestopt; de vereiste-sleutelcontrole in de uitvoeringskopie is hersteld. Er is geen
volledige OpenAlex-oogst en geen succesvolle OpenAlex-import te claimen. De gebruiker
is gevraagd `openalex_api_key` in de lokale ini in te vullen, zonder de sleutel in
chat te delen. Daarna kan alleen OpenAlex worden hervat, zonder Pure opnieuw te doen.

## Eindstatus

Pure heeft 6.684 records opgehaald. De abstractexport bevat 5.018 regels:
4.774 DOI-regels en 244 Pure-ID-regels. De add-on accepteert na validatie 4.765
unieke DOI-abstracts: 251 overgeslagen regels, twee identieke duplicaten en één
conflicterende DOI (twee rijen), `10.1093/jncimonographs/lgag003`.
De 251 overgeslagen regels bestaan uit 244 Pure-ID-records zonder DOI, vier lege
abstracts na HTML-normalisatie, twee conflicterende rijen en één ongeldige DOI.
De volledige Pure research-outputimport is afgerond met exitcode 0, inclusief
de normale auteur-/organisatiekoppelingen van deze parser. De OpenAlex-opdracht
stopte met exitcode 1 vóór het openen van de graph wegens de ontbrekende API-sleutel.
OpenAlex is dus nog niet geharvest/geïmporteerd; dit deel van de opdracht wacht op
het invullen van de sleutel. Een eerdere eerste-paginaproef is geen volledige oogst.

## Softwareverificatie

154 tests geslaagd inclusief de opt-in tests tegen de aparte testdatabase op 7695.
Nieuwe tests dekken bronprioriteit, HTML-normalisatie, conflicten, gecombineerde
invoerpadbescherming, bronvaste verwerking en transactionele provenance.
Zie [aanpassing 9](changes/009-pure-openalex-input.md).

Het gecombineerde manifest is voorbereid, maar kan pas na een geslaagde OpenAlex-
harvest als geheel worden gevalideerd. De Pure-invoer is al volledig gevalideerd.
Er is geen volledige classificatie van duizenden publicaties gestart; de echte
praktijkcontrole hieronder is bewust beperkt tot twee publicaties.

## Praktijkcontrole topicsprogramma

Twee werkelijk geharveste Pure-abstracts zijn met het lokale model geclassificeerd
en opgeslagen in de gewone lokale database (beide gelukt, geen fouten). Een
identieke herhaling sloeg beide over met nul LLM-aanroepen. De opgeslagen bron is
`pure` en alle eigen topicrelaties zijn aanwezig. Alle 4.765 geaccepteerde Pure-DOI's
hebben precies één corresponderende publicatienode in de lokale graph.

De volledige gecombineerde invoer staat klaar in `.runtime/harvest-2026/manifest.json`,
maar verwijst bewust ook naar het nog ontbrekende OpenAlex-bestand. Het programma
weigert die lijst zolang de tweede harvest ontbreekt. Er wordt geen oude export
of stilzwijgend lege OpenAlex-batch gebruikt.

Na beide geslaagde harvests, vanuit de repository:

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
