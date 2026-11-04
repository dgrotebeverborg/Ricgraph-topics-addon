# Ricgraph Topics-add-on: ontwerp

Status: uitvoering goedgekeurd; aangepast aan behoud bestaande harvestdata, 3 november 2026.

## Doel en afgesproken scope

Een afzonderlijk te installeren add-on voor Ricgraph 3.5 die na een geslaagde
harvest abstracts classificeert en DOI-topicrelaties aan de bestaande graph
toevoegt. Een volgende run verwerkt alleen nieuwe of gewijzigde input.
Een Explorer-uitbreiding maakt die resultaten doorzoekbaar.

De gebruiker heeft bevestigd dat de eerste Explorer-versie topics laat
zoeken/selecteren, publicaties toont die aan ALLE geselecteerde topics voldoen
en per publicatie de toegekende topics laat zien. Personen en organisaties
zijn buiten scope voor de nieuwe add-on. De gebruiker heeft vervolgens expliciet
gevraagd de bestaande 3.1-installatie naar 3.5 te upgraden met behoud van de reeds
geoogste data. Een naastliggende 3.5-omgeving is alleen de migratieproef en testomgeving;
het einddoel is de bestaande installatie omschakelen, niet opnieuw alles harvesten.
Tijdens voorbereiding blijft 3.1 beschikbaar als terugval. Bestaande personen,
organisaties, topics, affiliaties en SciGraph-data moeten wel behouden blijven.

## Vooraf: migratie met databehoud

- Maak eerst een inventaris en herstelbare databaseback-up inclusief alle labels,
  properties, relaties en schemaobjecten. Een kopie van actieve databasebestanden
  geldt niet als betrouwbare back-up.
- De live HTTP-audit toont Neo4j 5.27.0 Community; de lokale systeembinaries zijn
  2025.03.0. Stel de echte serverlocatie/backupmethode vast vóór fysiek herstel;
  verwar die installaties niet.
- Test herstel op een kopie en controleer aantallen, schema en custom data.
- Onderzoek migratie van identifiernamen/_key, categorie-labels, URL-lijsten en
  nieuwe optionele velden. Ontbrekende historische licentie/access-data blijft
  expliciet onbekend; niet invullen met verzonnen waarden.
- Behoud de extra OpenAlex domain/field-properties uit de lokale ini.
- Een sleutelconflict of niet-eenduidige conversie stopt de migratie vóór writes.
- Alleen na geslaagde herstel- en migratieproef de bestaande installatie omschakelen;
  geen onomkeerbare verwijdering van oude code, configuratie of data.
- Herlezen van lokale JSON-harvestbestanden is een eventuele aanvullende route,
  geen bewijs dat alle bestaande graphdata daarmee kan worden gereconstrueerd.

## Voorgestelde technische keuzes

- Ontwikkelen tegen de officiële tag `v3.5`, commit
  `262c738a74829933667bf64bebcaecfe90578bee`; de tag/commit vooraf opnieuw verifiëren.
  De eerder onderzochte main-commit `f937dcb` wijzigt daarna alleen `CITATION.cff`.
- Een afzonderlijke checkout, Python-omgeving en Neo4j-testinstance. Explorer
  op loopback-poort 3035; test-Neo4j op loopback-poorten 7485/7695 indien vrij.
  Geen hergebruik van de bestaande database als testomgeving.
- Python-package `ricgraph_topics` in deze repository, met CLI en afzonderlijke
  adapters voor input, model, graph en Explorer. Bestaande scripts blijven
  beschikbaar als referentie; nieuwe functionaliteit krijgt één gedeelde kern.
- Ricgraph 3.5-abstract-CSV's vormen de primaire invoer: `NAME`, `CATEGORY`,
  `VALUE`, `ABSTRACT`. `NAME=DOI`; geen volledige teksten in de graph.
- Uitbreiding 4 november 2026: expliciete Pure- en OpenAlex-brongroepen. Pure
  eerst, OpenAlex als aanvulling. Bron maakt deel uit van fingerprint en graphstatus;
  een latere OpenAlex-only run kan geen Pure-resultaat overschrijven. Binnenbronconflicten
  geven standaard een fout; expliciet conflicts=skip sluit de DOI uit alle bronnen uit.
  Zie aanpassing 9 en het uitvoeringsplan van 4 november voor details.
- Ollama lokaal. `qwen3.8:latest` is de eerste kandidaat, Nemotron is de
  vergelijking. Modelkeuze is voorlopig tot de inhoudelijke proef. De echte
  modeldigest, promptversie, topiccatalogus en embeddingmodel horen bij elke run.
- **Gebruikerscorrectie 3 november 2026:** de oorspronkelijke drie routes zijn
  het uitgangspunt: top vijf op het hele abstract, opgetelde top-vijf-scores per
  zin (daarna opnieuw top vijf), en zelfstandig gegenereerde LLM-termen die naar
  OpenAlex worden gematcht. Gewichten 0,8 / 0,6 / 1,0; maximaal tien eindtopics.
  Top-1-matches van LLM-termen tellen mee, top drie blijven inspecteerbaar.
  Afronding op twee decimalen vóór combinatie blijft behouden. De eerdere
  abstract-kandidaten/LLM-selectie is alleen een expliciete vergelijkingsvariant.
  Zie `docs/changes/003-original-classification.md` voor onderbouwde verschillen.
  Geen stilzwijgende LLM-fallback; geen claim dat scores kansen zijn.
- Eerste versie ondersteunt Neo4j; Memgraph-compatibiliteit wordt niet beloofd.
- Een lokale SQLite-classificatiecache bewaart gevalideerde modelresultaten op
  `(DOI, abstract-hash, pipeline-fingerprint)`, buiten de graph. Na een harvest
  die de graph opnieuw opbouwt kunnen bestaande classificaties zo opnieuw worden
  gekoppeld zonder alle abstracts opnieuw aan het LLM te geven. Deze cache bevat
  hashes, topic-ID's en provenance, geen volledige abstracts.
- De integratie gebruikt Ricgraph's databaseconfiguratie, driver en sleutel-
  conventies. Waar meerdere mutaties atomair moeten zijn, gebruikt de adapter
  één expliciete drivertransactie. Geen opeenvolging van losse autocommits.
- Explorer gebruikt het bestaande Topics-blueprint-aansluitpunt. Een kleine,
  controleerbare installatieaanpassing activeert de add-on; geen volledige
  fork van Explorer en geen globale importtrucs. Standaard Explorer blijft
  starten als de add-on niet geïnstalleerd is.

## Gedrag bij herhaalde harvests

1. Lees een manifest met alleen uitvoer van de huidige geslaagde harvest. Gebruik
   een eigen uitvoermap per harvestrun: de upstream OpenAlex-harvester schrijft
   bij nul abstracts geen nieuwe CSV en kan anders een oude CSV laten staan.
   Geen uitvoer betekent een lege batch, nooit hergebruik van een ouder bestand.
   Verwijdering
   uit één bestand betekent NIET dat een publicatie uit Ricgraph moet verdwijnen.
2. Normaliseer DOI's en witruimte in abstracts. Ontbrekende DOI/abstract wordt
   met reden overgeslagen. Identieke dubbele input wordt samengevoegd;
   conflicterende abstracts voor dezelfde DOI in dezelfde batch worden als
   conflict gerapporteerd, niet stilzwijgend overschreven.
3. Bereken een SHA-256-fingerprint over abstract en volledige pipelineconfiguratie.
   Vergelijk die met de laatst succesvol opgeslagen verwerking van die DOI.
4. Ongewijzigd en al in graph aanwezig: geen modelaanroep en geen graphmutatie.
   Bij ontbrekende graphstatus, bijvoorbeeld na een volledige herharvest, zoek
   eerst de exacte fingerprint in de lokale classificatiecache en koppel die
   opnieuw. Alleen een cachemiss vereist een nieuwe classificatie.
   `--reprocess` maakt een expliciete herverwerking met overslaan van de cache mogelijk.
5. Valideer LLM-uitvoer als een lijst van maximaal tien niet-lege onderzoekstermen;
   voeg identieke termen hoofdletterongevoelig samen en match ze via embeddings
   naar officiële OpenAlex-IDs. Een lege termenlijst is geldig en levert nul
   LLM-bijdrage; abstract- en zinsbijdragen blijven bestaan. Een netwerkfout,
   timeout of ongeldige JSON is een fout en leidt niet tot een stilzwijgende fallback.
6. Vereis dat de DOI-node uit de harvest al bestaat. Ontbrekende DOI's krijgen
   een foutstatus; de add-on maakt geen nieuwe publicaties uit eigen beweging.
7. Bewaar een gevalideerde classificatie in de lokale cache; dat is nog geen
   bewijs van een geslaagde graphschrijfoperatie. Vervang binnen één graphtransactie
   alleen de relaties die deze add-on bezit, schrijf
   de nieuwe relaties en markeer de DOI als succesvol met fingerprint/provenance.
   Bestaande topics/relaties van andere bronnen blijven behouden.
8. Na een crash vóór commit blijft de oude toestand intact. Na commit maar vóór
   het runrapport herkennen we de succesvolle graphstatus en classificeren we niet
   opnieuw. Een tweede gelijktijdige writer wordt geweigerd of geserialiseerd;
   de graphcommit controleert bovendien de verwachte vorige fingerprint.

De graphadapter moet expliciet kiezen hoe eigenaarschap op Ricgraph's relaties
wordt vastgelegd. Eigenaarschap op de gedeelde TOPIC-node alleen is onvoldoende.
De test bewijst behoud van relaties van andere bronnen, ook voor hetzelfde topic.
TOPIC-identiteit gebruikt OpenAlex-ID; weergavenamen kunnen wijzigen. De mapping
naar Ricgraph's `name/value/_key`-conventies wordt in de adapter vastgelegd en
getest met de daadwerkelijke 3.5-queries.

## Explorer

- Aansluiten op `/topicspage/` en de bestaande Topics-knop.
- Doorzoekbare topicselectie; maximaal 10 selecties, AND-logica.
- Publicatielijst met DOI-link en toegekende topics; lege resultaten duidelijk melden.
- Paginalimiet en expliciete volgende pagina; geen onbeperkte graphscan per request.
- Geen modelaanroepen tijdens het browsen.
- Alle invoer als queryparameters; HTML escapen. Topic-ID's blijven stabiel bij
  gewijzigde namen. De pagina leest actuele topicdata na een enrichment-run.
- De homepage-knop kan door Ricgraph's gecachte categorieën een refresh/herstart
  vereisen na de eerste import. Installatie/runinstructies beschrijven dit expliciet.

## Harvest-integratie en beheer

Een expliciete runner voert `harvest && topics` uit. Een mislukte harvest start
geen topicverwerking. De harvest blijft geslaagd als de vervolgstap faalt, maar de
runner rapporteert een afzonderlijke topics-fout en een niet-nul exitcode.
Hervatten van topics kan zelfstandig zonder opnieuw te harvesten.

Per run: aantallen gelezen, nieuw, gewijzigd, overgeslagen, fout en succesvol;
doorlooptijd, modeldigest en pipelinefingerprint. Geen sleutels of volledige
abstracts in standaardlogs. Credentials blijven in genegeerde lokale configuratie.
CSV-resultaten zijn controleerbare exports, geen transactieregister. De lokale
classificatiecache en graphstatus hebben verschillende rollen: hergebruik van
modelwerk respectievelijk bewijs dat een classificatie in deze graph is toegepast.

## Acceptatie

- 3.5-Explorer bereikbaar op een eigen poort en verbonden met de testdatabase.
- Kleine harvest-shaped dataset met bestaande DOI-nodes doorloopt de hele keten.
- Tweede identieke run: nul LLM-aanroepen, nul nieuwe nodes/relaties.
- Eén gewijzigd abstract: alleen die DOI opnieuw verwerkt; oude eigen relaties
  vervangen, relaties van andere bronnen ongewijzigd.
- Nieuwe DOI uit volgende harvest wordt correct verwerkt.
- Na volledige heropbouw van de testgraph worden gecachte classificaties opnieuw
  gekoppeld zonder LLM-aanroepen. Topics worden alleen aan bestaande DOI's gekoppeld.
- Een geslaagde harvest zonder abstracts gebruikt geen oude CSV van een eerdere run.
- Een manifest van een niet-ondersteunde abstractbron wordt afgewezen zonder mutaties.
- Foutinjectie vóór/na commit en ongeldige modeluitvoer verliezen geen eerder
  succesvolle resultaten; hervatten is veilig.
- Model- of cataloguswijziging wordt niet verward met een ongewijzigde run.
- Topicselectie in Explorer toont juiste doorsnede en per-publicatietopics.
- Inhoudelijke beoordeling van 20 gevarieerde abstracts. Drie eerdere
  kristallografieabstracts zijn een regressievoorbeeld, geen representatieve benchmark.
- Live productieharvest en definitieve omschakeling pas nadat de kleine volledige
  keten is beoordeeld. Geen automatische verwijdering van oude installaties/data.

## Uitvoering en beperkingen

Uitvoeren in afzonderlijke, geteste stappen. De omgeving laat schrijven toe in
de huidige workspace en `/tmp`. De standaard Podman-opdracht kon hier nog niet
starten: `/run/user/1000/libpod` is alleen-lezen binnen de sandbox. Een aparte
database is daarmee een expliciet te onderzoeken infrastructuurafhankelijkheid.
Docker is hier eveneens niet toegankelijk. Er zijn lokale Neo4j 2025.03.0-binaries
en Java 21 beschikbaar; onderzoek een zelfstandige instance met eigen HOME/CONF,
eigen data/logs en de hierboven genoemde loopback-poorten als alternatief;
zonder die database mogen unit-tests en dry-runs doorgaan, geen live-importclaim.
