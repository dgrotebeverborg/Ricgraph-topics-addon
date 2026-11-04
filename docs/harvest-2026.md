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

De OpenAlex-ini bevat geen API-sleutel. Een echte anonieme aanvraag voor UU/2026
slaagde (HTTP200, 8.785 resultaten). De lokale uitvoeringskopie laat daarom de
API-sleutel weg wanneer die ontbreekt en behoudt de bestaande organisatie-, jaar-
en veldselectie. Er is geen fictieve sleutel ingevuld en geen ini gewijzigd.

## Stand tijdens uitvoering

Pure heeft 6.684 records opgehaald. De abstractexport bevat 5.018 regels:
4.774 DOI-regels en 244 Pure-ID-regels. De add-on accepteert na validatie 4.765
unieke DOI-abstracts: 251 overgeslagen regels, twee identieke duplicaten en één
conflicterende DOI (twee rijen), `10.1093/jncimonographs/lgag003`.
De gewone graphimport is nog bezig; dit is nog geen geslaagde eindstatus.
OpenAlex volgt nadat de Pure-import voltooid is, om de graphwriters niet te laten
concurreren.

## Softwareverificatie

154 tests geslaagd inclusief de opt-in tests tegen de aparte testdatabase op 7695.
Nieuwe tests dekken bronprioriteit, HTML-normalisatie, conflicten, gecombineerde
invoerpadbescherming, bronvaste verwerking en transactionele provenance.
Zie [aanpassing 9](changes/009-pure-openalex-input.md).

De definitieve paired manifest en het startcommando worden gecontroleerd na beide
harvests. Het aanpassen en valideren van het topicsprogramma start niet automatisch
een classificatie van duizenden publicaties.
