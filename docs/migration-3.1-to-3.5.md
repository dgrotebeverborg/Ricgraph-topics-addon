# Ricgraph 3.1 naar 3.5 met behoud van data

Status op 3 november 2026: **upgrade uitgevoerd en volledig gevalideerd; Explorer 3.5 draait op poort 3030**.

## Uitgangspunt

De gebruiker wil de huidige installatie in `/home/david/ricgraph_venv` upgraden.
De bestaande harvest vertegenwoordigt veel werk en moet behouden blijven.
De officiële 3.5-release schrijft herinstallatie en herharvest voor; een directe
datamigratie is daarom maatwerk en moet eerst op een herstelde kopie worden bewezen.

De officiële tag `v3.5` staat klaar in de sibling-directory `../ricgraph-3.5`,
op commit `262c738a74829933667bf64bebcaecfe90578bee`.
De topics-code staat op branch `feat/ricgraph35-topics-addon`.

## Gemeten bestaande toestand

| Onderdeel | Waarde |
|---|---:|
| Live Neo4j | 5.27.0 Community |
| Alle nodes | 1.918.945 |
| Alle gerichte relaties | 7.119.622 |
| Nodes met label RicgraphNode | 1.907.980 |
| Overige nodes, waaronder SciGraph | 10.965 |
| DOI-nodes | 101.950 |
| Bestaande OPENALEX_TOPIC-nodes | 4.049 |
| Dubbele `_key`-groepen binnen RicgraphNode | 0 |
| RicgraphNode zonder `_key` | 0 |

De server rapporteert `/var/lib/neo4j/data` als datamap. De op schijf geïnstalleerde
Neo4j-binaries zijn 2025.03.0, terwijl het draaiende proces 5.27.0 rapporteert.
Backup/restore-tools moeten bij de echte bronversie passen; niet blind de lokale
binaries over de bestaande database laten draaien.

De database is meer dan een standaardharvest: er zijn AFFILIATION-nodes,
OpenAlex-topicdata, SciGraph-nodes en onder andere HAS_TOPIC/ABOUT-relaties.
Er staan 32 lokale JSON-harvestbestanden (~3 GB), maar die zijn geen volledige
back-up van al deze graphuitbreidingen.

## Concreet te migreren of te controleren

1. **Identifiers en sleutels.** 223.900 OPENALEX-nodes worden in nieuwe harvests
   OPENALEX_ID_PERS genoemd, 196.359 PURE_UUID_PERS worden PURE_ID_PERS en
   30.376 PURE_UUID_RESOUT worden PURE_ID_RESOUT. De bijbehorende `_key` verandert
   mee. De eerste exacte name/value-conflictcontrole vond geen bestaande
   bestemmingsnodes; een definitieve migratie moet ook genormaliseerde sleutels
   en case-insensitive botsingen controleren vóór enige mutatie.
2. **Labels.** Alle huidige Ricgraph-nodes hebben alleen RicgraphNode. 3.5 gebruikt
   onder meer RicgraphPersonRoot, RicgraphPerson, RicgraphOrganization en
   RicgraphResearchResult voor queries. Voeg labels volgens de 3.5-constanten toe;
   behoud alle bestaande labels en laat niet-Ricgraph-nodes ongemoeid.
3. **URL-properties.** `url_main` en `url_other` zijn bij alle 1.907.980 Ricgraph-nodes
   strings. 3.5 verwacht URL-lijsten. Converteer bestaande waarden zonder informatie
   te verliezen; test lege, ontbrekende en al geconverteerde waarden.
4. **Nieuwe velden.** `access`, `license` en `url_asset` ontbreken. Gebruik expliciet
   onbekende/lege waarden conform de 3.5-conventies. Een historische open-accessstatus
   kan niet uit ontbrekende data worden afgeleid.
5. **Lokale configuratie.** Behoud `openalex_domain_id`, `openalex_domain_label`,
   `openalex_field_id`, `openalex_field_label` naast de 3.5-properties. Oude ini niet
   blind kopiëren of vervangen. Behoud de volledige originele ini als privé-back-up.
6. **Niet-eigen gegevens.** Bewaar alle properties, bronnen, historie, relatieproperties,
   schemaobjecten en niet-Ricgraph-data. Een standaard Ricgraph-CSV-export is hiervoor
   niet zonder verificatie voldoende.

## Vereiste uitvoeringsvolgorde

1. Leg een rustig moment vast zonder harvest/andere writers.
2. Maak een consistente back-up met een passende Neo4j-methode. Een gewone kopie
   van actieve databasebestanden geldt niet als herstelbewijs.
3. Herstel de back-up in een afzonderlijke testinstance; controleer aantallen,
   relaties, custom properties, schema en geselecteerde graphpaden.
4. Test de conversies op die kopie, inclusief stoppen bij conflicten en opnieuw
   uitvoeren zonder extra veranderingen. Bewaar een vóór/na-rapport.
5. Start 3.5 Explorer tegen de gemigreerde kopie. Test startpagina, publicatiezoeken,
   bestaande relaties en de nieuwe topics-aansluiting. Controleer dat aanvullende
   bestaande applicaties niet van de hernoemde identifiers afhangen.
6. Schakel de bestaande installatie in een onderhoudsmoment om. Eerst writers en
   Explorer stilleggen, definitieve back-up, geteste migratie, code/config omschakelen,
   gezondheid controleren. Oude code/config en back-up blijven als terugval beschikbaar.
7. Hervat harvests pas nadat de controles slagen. Nieuwe ontbrekende metadata kan
   later gericht worden aangevuld; geen volledige externe herharvest als standaardroute.

## Uitvoering met volledige toegang

De eerdere sandboxbeperking is opgeheven. Een aparte Neo4j-testserver draait op
Bolt 7695 / HTTP 7485. De oorspronkelijke server blijft op Bolt 7687.

De volledige logische back-up staat privé in `.runtime/backup-31/`. Deze bevat
alle nodes, labels, properties, relaties en relatieproperties, plus schema en
bestandschecksums. Het bron-bookmark was gelijk vóór en na de export: er waren
geen commits tijdens het maken van de snapshot. Dit is geen kopie van actieve
databasebestanden. De pickle-bestanden zijn uitsluitend voor deze zelfgemaakte,
vertrouwde lokale back-up; laad nooit bestanden van derden met dit script.

De volledige back-up is teruggezet en per record gecontroleerd met deterministische
hashes, aantallen en oorspronkelijke node-identiteiten. Ook alle oorspronkelijke
schemaobjecten zijn aanwezig op de testserver. De code/config/package-back-up staat
in `.runtime/install-backup-31/`; runtime-bestanden worden niet gecommit.

De conversie weigert botsende sleutels en overschrijft nodes uitsluitend als hun
properties en labels na het verkrijgen van een transactielock nog overeenkomen
met de gelezen versie. Een conflict draait de hele batch terug. Een herstart
accepteert uitsluitend exact oorspronkelijke of exact geconverteerde bronrecords.
Voordat de bestaande installatie wordt omgezet, moet een volledige testcontrole
slagen. De controlereceipt is gekoppeld aan hashes van script, transformaties,
backupmanifest en categorie-regels. Ook de bestaande database wordt na conversie
volledig vergeleken, met een ongewijzigd bookmark tijdens die controle.

## Bewezen op de testkopie

- Eerste conversie: 1.907.980 Ricgraph-nodes aangepast; totaal 1.918.945 nodes
  en 7.119.622 relaties behouden.
- Tweede conversie: nul wijzigingen.
- Volledige vergelijking met de verwachte transformatie van de back-up geslaagd,
  inclusief alle aanvullende graphdata; bookmark stabiel tijdens de controle.
- 15 tests geslaagd, inclusief echte database-tests voor batchrollback bij
  gelijktijdige wijzigingen.
- Explorer 3.5 op poort 3035: zes HTTP-controles geslaagd voor startpagina,
  DOI-zoeken, topics-route, publicatiedetails/resultaten en persoonsrelaties.
  Er was geen browser beschikbaar voor visuele controle. De topics-route is
  nog de upstream placeholder, niet de geplande topics-add-on.

## Bestaande installatie: voltooid

`/home/david/ricgraph_venv` gebruikt nu de officiële Ricgraph 3.5-release.
110 upstream-bestanden zijn overgezet; aanvullende lokale bestanden zijn behouden.
De oorspronkelijke Neo4j-server en database zijn blijven bestaan; er is geen
Neo4j-engine-upgrade en geen externe herharvest uitgevoerd.

De volledige controle van de bestaande database is geslaagd: alle verwachte
nodegegevens en alle relaties komen overeen, inclusief uitbreidingen. Er zijn
nog steeds 1.918.945 nodes, 7.119.622 relaties, 101.950 DOI-nodes en 4.049
OPENALEX_TOPIC-nodes. De oude identifiers zijn vervangen, met behoud van hun
aantallen; de definitieve controle vond geen ontbrekende of dubbele `_key`.

Explorer draait op <http://127.0.0.1:3030>. Dezelfde zes HTTP-controles slagen
daar; versie en importpad zijn gecontroleerd in de bestaande omgeving.
De topics-add-on is nog niet gebouwd. Het bestaan van de upstream topics-route
is geen bewijs van werkende topicclassificatie of gecombineerde topicfilters.

### Opnieuw starten en bewijsbestanden

De Explorer is als gebruikersproces gestart, niet als nieuwe systeemservice.
Na het stoppen van de huidige Explorer kan hij opnieuw worden gestart met:

```bash
cd /home/david/ricgraph_venv
bin/python ricgraph_explorer/ricgraph_explorer.py
```

De testomgeving gebruikt `.runtime/venv35/bin/python .runtime/start_explorer35.py`
vanuit de add-on-repository en de afzonderlijke Neo4j in `.runtime/neo4j35`.
Privécredentials staan in `.runtime/test-db.json` en de bijbehorende ini;
gebruik deze nooit voor de bestaande database. De testkopie blijft beschikbaar.

Bewijs staat in `.runtime/backup-31/restore-verified.json`,
`test-upgrade-verified.json`, `source-conversion.json` en
`source-upgrade-verified.json`, en in `.runtime/explorer-source-checks.json`
en `.runtime/activation-manifest.json`. Het log van de tweede testconversie
(`.runtime/test-validation.log`) toont nul wijzigingen. De gebruikte scripts
zijn tevens gearchiveerd onder `.runtime/backup-31/migration-tools/`.

Teruggaan naar 3.1 vereist **zowel** herstel van de oorspronkelijke graphback-up
naar een lege database als herstel van de bijbehorende oude code/config/package.
Alleen oude code terugzetten tegen de geconverteerde graph is geen terugvalpad.
De volledige restore is op een aparte database bewezen; voer herstel nooit uit
over een gevulde bestaande graph. Bewaar de volledige afgeschermde `.runtime/`
met back-ups en uitvoerscripts; deze staat bewust niet in Git.

## Herhaalbare audit

Het script `scripts/migration/audit_ricgraph.py` bevat vaste leesqueries en
verwerkt Neo4j HTTP-responses tot een rapport. Het wijzigt geen database en
verwerkt geen credentials.

```bash
python3 scripts/migration/audit_ricgraph.py --print-request \
  --output .runtime/migration/request.json
```

Laat dit verzoek uitvoeren door een geautoriseerde databaseclient en bewaar de
HTTP-response. Authenticatie blijft in lokale, afgeschermde configuratie; zet geen
wachtwoord op de commandoregel of in versiebeheer.

```bash
python3 scripts/migration/audit_ricgraph.py \
  --responses .runtime/migration/inventory-response.json \
  --old-config /home/david/ricgraph_venv/ricgraph.ini \
  --new-config ../ricgraph-3.5/ricgraph.ini-sample \
  --output .runtime/migration/audit-report.json
python3 -m pytest -q
```

Een auditrapport is nadrukkelijk geen geslaagde migratie of back-up. Zelfs zonder
gevonden conflicten blijven `backup_verified` en `ready_for_upgrade` op `false`.
