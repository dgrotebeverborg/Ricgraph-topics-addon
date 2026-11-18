# 016 — Grootschalige topicimport in Ricgraph

Op verzoek van de gebruiker is op 17 november 2026 daadwerkelijk naar de bestaande
Ricgraph-database geschreven. De scope is de bestaande 2026 Pure/OpenAlex-harvest
met beschrijvingen van minimaal 80 tekens na uitsluiten van URL's. Pure gaat voor
OpenAlex. RSD-invoer uit de eerdere softwareproef is niet als Pure vermomd en is
geen onderdeel van deze import. Er is geen nieuwe harvest uitgevoerd.

## Resultaat

- 9.321 bronkandidaten na invoercontrole en bronprioriteit.
- 365 categorieverschillen met bestaande graph-nodes uitgesloten; categorieën
  zijn niet aangepast om de controle te laten slagen.
- 8.956 items geclassificeerd met de lokale OpenAlex v2-classifier op GPU.
- 10 lege selecties op skip: bestaande topictoekenningen blijven daar intact.
- **8.946 items geschreven, 12.751 topictoekenningen, 0 importfouten.**
- De add-on had vóór deze import 3 verwerkte items en heeft er nu 8.946;
  de eerdere 3 vallen binnen deze batch en zijn met de nieuwe methode bijgewerkt.
- 4.652 Pure- en 4.294 OpenAlex-invoerrecords geïmporteerd.
- Onder andere 5.495 journal articles, 476 datasets, 98 software-items en
  22 media-items. De overige categorieën staan in het lokale verificatierapport.

De GPU bleek buiten de sandbox beschikbaar. De modelrun duurde ongeveer 30 minuten.
De bronbestanden, gewichten en taxonomie zijn vastgelegd met hashes. De selectie
is score **strikt > 0,10**, maximaal vier topics. Bij 2.783 van de 8.956
classificaties is de modeltekst afgekapt. Dit is een automatische toekenning;
de eerdere kwalitatieve AI-beoordelingen zijn geen menselijke validatie.

## Uitvoering en bescherming

1. Bestaande identiteit, volledige identifier en categorie vooraf tegen de
   productiedatabase op localhost:7687 gecontroleerd.
2. De officiële dry-run: 8.946 mogelijke writes, 10 skips, 0 fouten, 0 writes.
3. Snapshot van de betrokken nodes, alle oorspronkelijke properties, gerichte
   externe relaties met properties, bestaande eigen topicrelaties en topicnodes.
4. Import in 19 partities: eerst 100, daarna maximaal 500 items per partitie.
   Elke partitie is vóór doorgaan gecontroleerd op topics, beide relatierichtingen,
   behoud van originele nodeproperties en exacte inhoud van externe relaties.
5. De opgeslagen baseline-revisie is verbonden aan de bestaande optimistische
   transactiecontrole; tussentijdse add-onwijzigingen worden geweigerd.
6. Herhaalde dry-run over alle partities: **8.946 unchanged, 0 would_write,
   0 failed**. Daarna volledige onafhankelijke databasecontrole geslaagd.

Alleen relaties van `ricgraph-topics-addon/v1` worden vervangen. Broneigen
topicrelaties en auteur-/organisatiekoppelingen blijven behouden. Er zijn geen
nieuwe onderzoeksitems gemaakt en geen bestaande itemcategorieën gewijzigd.
Gedeelde topicnodes worden hergebruikt; de classificatieherkomst is opgeslagen
in de eigen `_rt_*`-properties en de resultaatbestanden.

## Verificatie en grenzen

- Volledige suite inclusief de afzonderlijke testdatabase: **223 passed**.
  De testserver draaide alleen op 7695, met een andere database-identiteit.
- Vier aanvankelijk falende regressiecontroles voor bulkbeveiliging zijn
  geslaagd na correctie; vijf controles slagen inclusief een echte testimport.
- Codebeoordeling wees op bescherming tegen tussentijdse wijzigingen, vergelijking
  van externe relatie-inhoud en hervatten van classificatie na gedeeltelijke
  bestandspublicatie of een onderbroken laatste cache-regel. Deze zijn aangescherpt.
- De laatste productiecontrole bevestigt alle 8.946 geselecteerde topiclijsten,
  heen- en terugrelaties en behoud van oorspronkelijke properties/relaties.
- De huidige Explorer-code is via Flask tegen de productiedatabase gecontroleerd:
  startpagina van de Topics-add-on, details voor vier itemsoorten en AND-selectie.
  Er is geen live Explorer-server gestart; geen visuele browseracceptatie geclaimd.

De tijdelijke testserver was aanvankelijk niet bereikbaar; de eerste testpogingen
zijn daarom geen geslaagde runs. Een begrensd testproces hield de afzonderlijke
server daarna in de voorgrond in leven met Java 21; de volledige suite slaagde.

## Bewijsbestanden

- Workspace-hoofdmap: `topics-import-2026.html` met aantallen en voorbeelden.
- Private runmap `.runtime/bulk-20261117/`: voorbereiding, source/graph-exclusions,
  `classified.json`, `import-ready.json`, `import-plan.json`, de 19 batchbestanden,
  rapporten per batch, `repeat-dry-run.json`, `verification.json` en uitvoerlogs.
- `before-import.json` bevat de snapshot voor deze import; dit is geen volledige
  back-up van de gehele database. De hash staat in import-plan en verification.
- De opgeslagen partities zijn de daadwerkelijk geïmporteerde artefacten. Gebruik
  die voor een identieke herhaalcontrole; het totale classificatiebestand is het
  oorspronkelijke bronresultaat vóór partitionering.

De runtime-scripts zijn lokale uitvoerhulpmiddelen; de productcode is voor deze
import niet gewijzigd. Een inhoudelijke vervolgbeoordeling en verdere uitbreiding
van RSD-invoer blijven aparte werkzaamheden.
