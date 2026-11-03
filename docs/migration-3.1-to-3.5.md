# Ricgraph 3.1 naar 3.5 met behoud van data

Status op 3 november 2026: **inventaris afgerond; upgrade nog niet uitgevoerd**.
Er zijn uitsluitend leesqueries op de bestaande database uitgevoerd.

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

## Wat momenteel blokkeert

Deze sessie mag alleen schrijven in de projectworkspace en `/tmp`. De bestaande
installatie, systeemservice en databaseopslag vallen daarbuiten.
Docker-toegang is geweigerd; Podman kan zijn runtime-directory niet schrijven.
Ook een zelfstandige Neo4j met eigen HOME/CONF binnen `.runtime/neo4j35` is
geprobeerd: hij stopt bij het openen van Bolt-poort 7695 met
`newSocketStream(..) failed: Operation not permitted`.

Er is geen consistente databaseback-up gemaakt of hersteld, er draait geen 3.5
Explorer en er is geen migratie uitgevoerd. Voor uitvoering is een omgeving nodig
die de testserver mag starten en vervolgens de bestaande installatie/service mag
beheren. Dit is een sandboxbeperking, geen inhoudelijk bezwaar tegen de upgrade.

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
