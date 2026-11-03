# Ricgraph Topics Add-on Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bestaande Ricgraph 3.1 naar 3.5 brengen met behoud van geoogste data, daarna een herhaalbare topics-stap na harvests en een werkende Topics-pagina.

**Architecture:** Een afzonderlijk Python-package verwerkt harvest-abstracts via lokale Ollama en officiële OpenAlex-topics. Een graphadapter schrijft resultaten en verwerkingsstatus atomair; Explorer leest deze resultaten zonder modelaanroepen. De upgrade is beproefd op een aparte 3.5-omgeving en database; de bestaande installatie is daarna met databehoud omgezet.

**Tech Stack:** Python, Ricgraph 3.5, Neo4j Python driver, SQLite, Ollama HTTP API, sentence-transformers, NumPy, Flask/Connexion, pytest.

**Spec:** `../specs/2026-11-03-ricgraph-topics-addon-design.md`

## Global Constraints

- Personen en organisaties zijn buiten scope.
- Eerste versie gebruikt uitsluitend OpenAlex als abstractbron.
- De bestaande Ricgraph 3.1-installatie blijft tijdens voorbereiding beschikbaar als terugval; het einddoel is omschakelen naar 3.5 met databehoud.
- Eerste versie ondersteunt Neo4j; Memgraph-compatibiliteit wordt niet beloofd.
- Geen volledige teksten in de graph.
- Geen automatische terugval die als geslaagde LLM-classificatie wordt opgeslagen.
- Geen modelaanroepen tijdens het browsen.
- Credentials blijven in genegeerde lokale configuratie.
- Geen automatische verwijdering van oude installaties/data.
- Geen writes naar bestaande database tijdens ontwikkeling; onderscheid testdatabase verifiëren vóór iedere integratierun.
- Uitvoering door de hoofdagent, stap voor stap; resultaten en eventuele blokkades hier bijhouden.

## Review Focus

- Tegenstrijdige abstracts voor één DOI mogen niet willekeurig een winnaar krijgen: taak 2.
- Modelalias met nieuwe digest of topiccatalogus met andere volgorde moet verwerking vernieuwen: taak 3/5.
- Crash tussen graphcommit en rapportage mag geen dubbele verwerking geven: taak 4/5.
- Gedeelde topics/relaties van andere bronnen moeten herclassificatie overleven: taak 4.
- Topicnaam met HTML en overlappende paginering mogen Explorer niet breken: taak 6.
- Volledige graphheropbouw mag geen onnodige herclassificatie veroorzaken; lege harvest mag geen oude abstract-CSV lezen: taak 5.

## Werkvolgorde en controlepunten

0. Live-inventaris, herstelbare back-up en migratieanalyse van bestaande graph.
1. Geïsoleerde Ricgraph 3.5 omgeving en proef op herstelde databasekopie.
2. Herbruikbare invoer en configuratie.
3. Lokale classificatie en modelvergelijking.
4. Veilige graphmutaties.
5. Hervatbare verwerking na harvest.
6. Topics in Explorer.
7. Volledige keten, beheerinstructies en oplevering.

Na elke taak: gerichte tests, status bijwerken en een afzonderlijke commit in de
add-on-repository indien Git-writes zijn toegestaan. Een mislukte controle blijft
zichtbaar; geen volgende afhankelijke taak als geslaagd markeren.

### Task 0: Databehoud bij upgrade

**Files:** `scripts/migration/audit_ricgraph.py`, `tests/test_migration_audit.py`,
`docs/migration-3.1-to-3.5.md`; privé-snapshots/configuratie uitsluitend in `.runtime/`.

- [x] Inventariseer live Neo4j-versie, aantallen, labels, typen, schema en custom properties met alleen leesqueries.
- [x] Identificeer de daadwerkelijke Neo4j-instance en maak een consistente, herstelbare back-up; een live bestandenkopie is niet voldoende.
- [x] Herstel de back-up naar aparte instance; verifieer alle nodes/relaties en niet-Ricgraph-data.
- [x] Maak een geteste migratie met preflight-conflictcontrole voor identifiers/_key, labels, URL-lijsten en onbekende nieuwe properties; behoud alle custom data.
- [x] Test 3.5 Explorer op de gemigreerde kopie en vergelijk aantallen en gerichte steekproeven.
- [x] Schakel bestaande installatie pas om na geslaagde proef, met terugvalpad en behoud van brondata. Geen herharvest van externe bronnen als standaardroute.

### Task 1: Geïsoleerde 3.5-omgeving

**Files:** nieuwe sibling-checkout `../ricgraph-3.5/`; lokaal genegeerde `.runtime/`;
`.runtime/start_explorer35.py`, `docs/migration-3.1-to-3.5.md`, `.gitignore`.

**Interfaces:** Explorer `http://127.0.0.1:3035`; Neo4j testendpoint
`bolt://127.0.0.1:7695`; configpad en testdatabase-identiteit worden aan volgende
taken beschikbaar via `.runtime/test-db.json` en `.runtime/venv35/ricgraph.ini`; geen wachtwoorden in docs.

- [x] Verifieer tag v3.5 en maak een onafhankelijke checkout/venv in de workspace (inclusief connexion/unidecode; werkende 3.5-installatie).
- [x] Controleer beschikbare database-runtime en vrije poorten. Onderzoek de Podman-sandboxfout zonder de bestaande instance te veranderen.
- [x] Als containers niet beschikbaar zijn: gebruik lokale Neo4j 2025.03.0-binaries met Java 21 en eigen HOME/CONF/data/logs binnen `.runtime/`; geen systeemconfiguratie aanpassen.
- [x] Maak aparte testdatabase met eigen dataopslag; bind alleen aan loopback.
- [x] Bouw ricgraph.ini op vanuit 3.5-sample met uitsluitend testdatabasecredentials; kopieer niet blind de oude ini.
- [x] Start upstream Explorer via expliciete launcher op 3035 en controleer versie/importpad/database-identiteit plus HTTP 200.
- [x] Documenteer start/stop/configuratie; 3.1 bleef tijdens voorbereiding op 3030 beschikbaar en is na geslaagde test gecontroleerd vervangen door 3.5.

**Gate:** zonder bereikbare aparte database alleen onafhankelijke unit/dry-run-taken uitvoeren. Geen import in de bestaande graph als workaround.

### Task 2: Invoercontract, configuratie en CLI

**Files:** `pyproject.toml`, `src/ricgraph_topics/{__init__,models,config,inputs,cli}.py`,
`tests/test_inputs.py`, `tests/test_config.py`, `tests/fixtures/abstracts.csv`.

**Interfaces:** `AbstractRecord(doi: str, category: str, abstract: str)`;
`read_abstract_csv(path: Path) -> InputBatch` (records, issues en aantallen);
`load_settings(path: Path) -> Settings`; CLI `ricgraph-topics run --config PATH --input MANIFEST --dry-run` in deze fase.
`--input` is een manifest met `source` en expliciete CSV-paden.
Volledige verwerking en `--reprocess` volgen bij taak 5.

- [x] Schrijf falende tests: DOI-URL normaliseren; UTF-8/quoted multiline CSV; lege abstract/DOI; identieke dubbelen samenvoegen; conflicterende dubbelen rapporteren; ontbrekende kolommen afwijzen.
- [x] Test manifest `source=openalex`; wijs andere bronwaarden vóór model- of graphaanroepen af.
- [x] Run `python -m pytest tests/test_inputs.py tests/test_config.py -q`; verwacht falende contracttests vóór implementatie.
- [x] Implementeer types, CSV-reader en TOML-configuratie met paden relatief aan configuratiebestand, expliciete validatiefouten en zonder import-time netwerkverkeer.
- [x] Voeg package-entrypoint toe; `--help` werkt zonder Ricgraph-database/model.
- [x] Herhaal tests; test CLI vanuit een andere werkmap.

Uitgevoerd als **aanpassing 1**, beschreven in
[`docs/changes/001-abstract-input.md`](../../changes/001-abstract-input.md).
48 tests geslaagd, 2 database-tests bewust overgeslagen; geïnstalleerde CLI vanuit `/tmp` gecontroleerd.

### Task 3: Classificatie met Ollama

**Files:** `src/ricgraph_topics/{catalog,embeddings,ollama,classifier}.py`,
`tests/test_catalog.py`, `tests/test_ollama.py`, `tests/test_classifier.py`,
`scripts/evaluate_topics.py`.

**Interfaces:** `Topic(id: str, name: str, description: str)`;
`Classification(topic_ids: tuple[str, ...], model_digest: str, fingerprint: str)`;
`Classifier.classify(record: AbstractRecord) -> Classification`.

- [x] Schrijf falende tests voor cataloguscache-invalidatie bij model/inhoud/volgorde, onbekende gekozen ID, dubbele ID, te veel topics, lege geldige selectie, timeout, HTTP-fout en ongeldige JSON.
- [x] Run `python -m pytest tests/test_catalog.py tests/test_ollama.py tests/test_classifier.py -q`; verwacht falen op ontbrekende componenten.
- [x] Implementeer catalogus/caching met SHA-256-manifest inclusief modelidentiteit en geordende topics. Controleer cache uit oude repo; herbouw bij onbekende provenance.
- [x] Implementeer Ollama-client met timeout, begrensde retries voor tijdelijke fouten, JSON-schema en modeldigest uit `/api/tags`/`/api/show`; pin digest per run en detecteer wijziging.
- [x] Implementeer top-20 kandidaatselectie en maximaal 5 ID's uit kandidaatset; abstract expliciet als data behandelen, instructies daarin niet opvolgen. Geen claims dat scores kansen zijn.
- [x] Run contracttests en een echte lokale proef. Vergelijk Qwen en Nemotron op dezelfde 20 gevarieerde abstracts en registreer latency, schemafouten en topicdekking.
- [ ] Laat de menselijke relevantiebeoordeling invullen; gevraagd via de vergelijking in `.runtime/classification/review.md`. Geen kwaliteitsclaim zolang deze ontbreekt.
- [x] Leg voorlopige modelkeuze en onbeoordeelde kwaliteit expliciet vast; geen onterecht automatisch kwaliteitskeurmerk.

Technische wijziging uitgevoerd als **aanpassing 2**, beschreven in
[het wijzigingsverslag](../../changes/002-local-classification.md).
81 tests geslaagd, 2 overgeslagen; beide modellen 20/20 technisch geslaagd.
Ruling: reeds geïnstalleerde Ollama/Nomic-embeddings gebruikt in plaats van een
nieuwe SentenceTransformer-download; daadwerkelijke digest en prefixes zitten
in de cache-identiteit. Modelkeuze blijft voorlopig; taak 3 heeft nog het
bovenstaande menselijke controlepunt open.

#### Gebruikerscorrectie: oorspronkelijke methode herstellen (aanpassing 3)

De gebruiker heeft de vereenvoudiging van de oorspronkelijke methode afgewezen.
De standaard is nu de oorspronkelijke abstract-/zins-/LLM-fusie met gewichten
0,8/0,6/1,0 en maximaal tien eindtopics. De kandidaatselectiemethode van hierboven
blijft uitsluitend beschikbaar voor vergelijking; de eerdere afvinkpunten
beschrijven de historische uitvoering van aanpassing 2.

- [x] Oorspronkelijke functies en afkap-/afrondingsregels onderzocht.
- [x] Drie routes hersteld met bewijs per topic en zonder stilzwijgende fallback.
- [x] Regressietests inclusief vergelijking met de echte oude samenvoegfunctie.
- [x] Proef op dezelfde twintig abstracts afgerond en verslag gecontroleerd: beide modellen 20/20, 99 tests geslaagd en 2 overgeslagen. Nieuwe beoordeling in `.runtime/classification/review-fusion.md`.
- [ ] Menselijke relevantiebeoordeling; geen model- of kwaliteitswinnaar veronderstellen.

Zie [aanpassing 3](../../changes/003-original-classification.md).

### Task 4: Atomaire graphadapter

**Files:** `src/ricgraph_topics/{graph,identity}.py`, `tests/test_graph.py`,
`tests/integration/test_graph_transactions.py`.

**Interfaces:** `GraphStore.get_state(doi: str) -> ProcessingState | None`;
`GraphStore.replace_topics(record: AbstractRecord, result: Classification, expected_fingerprint: str | None) -> None`;
`ProcessingState(fingerprint: str, topic_ids: tuple[str, ...])`.

- [x] Onderzoek in 3.5 de `_key`-opbouw, labels, relatieconventies, bronregistratie en caching. Leg de gekozen mapping voor stabiele topic-ID's en relatie-eigenaarschap vast in `docs/development.md` vóór implementatie.
- [x] Schrijf falende tests voor bestaande DOI vereist, herhaling zonder dubbelen, topicnaamwijziging met behoud van identiteit, relaties van andere bronnen behouden, eigen oude relaties vervangen, lege selectie en rollback bij fout.
- [x] Implementeer adapter met parameters in Cypher, vaste eigen source-ID en één transactie voor relatievervanging plus verwerkingsstatus; gebruik de Ricgraph-driver/configuratie en sleutelconventies.
- [x] Geef databaseconstraints/indexen een eigen naam en initialiseer idempotent. Test dat concurrerende/stale commits geen nieuwere classificatie overschrijven.
- [x] Run unit-tests; daarna `python -m pytest tests/integration/test_graph_transactions.py -q` uitsluitend met expliciete testdatabaseconfiguratie. Controleer endpoint-identiteit vooraf.

### Task 5: Incrementele runner en harvest-koppeling

**Files:** `src/ricgraph_topics/{pipeline,reporting,locking,cache}.py`,
`scripts/run_harvest_and_topics.py`, `tests/test_pipeline.py`, `tests/test_harvest_runner.py`.

**Interfaces:** `run_pipeline(records: list[AbstractRecord], classifier: Classifier, store: GraphStore, reprocess: bool = False) -> RunReport`;
`RunReport` bevat `read`, `unchanged`, `succeeded`, `failed`, `conflicts`, duur en pipeline-identiteit.
`ClassificationCache.get(doi: str, fingerprint: str) -> Classification | None` en
`ClassificationCache.put(doi: str, result: Classification) -> None` gebruiken SQLite;
cache-entry is geen succesvolle graphcommit. Het rapport onderscheidt `cache_hits`
en `model_calls` van daadwerkelijke graph-updates.

- [x] Schrijf falende tests: eerste run verwerkt alles; tweede run roept LLM nul keer aan; één abstract/modeldigest/cataloguswijziging triggert herverwerking; nieuwe DOI verwerkt; mislukte DOI kan worden hervat; fout vóór/na commit; twee writers.
- [x] Voeg tests toe: graph volledig heropgebouwd maar cache intact geeft nul LLM-aanroepen en herstelde topicrelaties; cache ontbreekt geeft normale classificatie; lege huidige harvest gebruikt nooit vorige CSV.
- [x] Implementeer fingerprint over genormaliseerd abstract en alle relevante classifierinstellingen; graphstatus is bron van waarheid voor voltooide verwerking.
- [x] Implementeer writer-lock, foutstatus per publicatie en rapportage. Een mislukte batch verwijdert geen oude resultaten. Dry-run schrijft niet naar graph of successtatus.
- [x] Implementeer SQLite-cache met unieke `(doi, fingerprint)`-sleutel, atomair bewaren van gevalideerde classificaties en expliciete cache-bypass bij `--reprocess`. Bij ontbrekende graphstatus eerst cache raadplegen, daarna opnieuw materialiseren.
- [x] Implementeer harvest-wrapper met argumentlijsten, zonder shellinterpolatie: topics alleen na exitcode 0; topics apart hervatbaar; partiële fouten geven niet-nul exitcode.
- [x] Gebruik een eigen uitvoermap per harvest en schrijf een manifest met uitsluitend die run's abstractbestanden; lege manifest is geldige lege batch. Pas upstream-bestandspaden expliciet aan via wrapperconfiguratie, nooit stilzwijgend oude exports zoeken.
- [x] Run `python -m pytest tests/test_pipeline.py tests/test_harvest_runner.py -q` en een echte tweemaal-herhaalde kleine batch tegen testdatabase.

### Task 6: Explorer-add-on

**Files:** `src/ricgraph_topics/explorer/{__init__,queries,views}.py`,
`src/ricgraph_topics/explorer/templates/topics.html`,
`integration/ricgraph-3.5-topics.patch`, `tests/test_explorer.py`.

**Interfaces:** `create_topics_blueprint(store: GraphStore) -> Blueprint`;
de bestaande blueprintnaam `topicspage` en route `/topicspage/` blijven behouden;
queryparameters `topic` (herhaald), `q` en paginacursor; DOI-detailquery voor topiclijst.

- [x] Schrijf falende HTTP-tests voor lege selectie, topiczoeken, AND-doorsnede, maximaal 10 selecties, geen resultaten, ongeldige cursor, paginering, HTML-escaping en nul modelaanroepen.
- [x] Implementeer begrensde queries met stabiele sortering en `DISTINCT` voor meerdere verbindingen; toon topics per DOI en links via upstream-conventies.
- [x] Maak kleine versiegebonden installatiepatch die het upstream-placeholder-blueprint vervangt als de add-on geïnstalleerd is, met nette fallback. Geen dubbele routenamen of vervanging van de volledige Explorer.
- [x] Gebruik 3.5 HTML-/tabelhulpfuncties waar passend; test actieve topiccategorie/homepage-knop en zichtbaarheid na vervolgrun.
- [x] HTTP-, Flask- en echte Neo4j-controles voor pagina, links, selectie en paginering.
- [ ] Visuele browseracceptatie: browsertool gaf geen beschikbare browser.

### Task 7: Acceptatie en overdracht

**Files:** `tests/integration/test_harvest_to_explorer.py`, `README.md`,
`docs/operations.md`, `docs/evaluation.md`.

- [x] Doorloop eerste harvest-shaped batch → topics → Explorer, identieke herhaling, gewijzigd abstract, nieuwe DOI, volledige graphheropbouw met intacte cache, lege harvest, fout/herstel en behoud van niet-eigen relaties.
- [x] Controleer dat de inmiddels naar 3.5 bijgewerkte productieomgeving geen topicsuitrol heeft gekregen.
- [x] Run volledige testsuite; onderscheid unit-, live- en overgeslagen tests expliciet.
- [x] Documenteer installatie/versiematrix, lokale secrets, start/stop, harvest-aanroep, hervatten, geforceerde herclassificatie, cache-invalidatie en verwijderen van uitsluitend eigen resultaten.
- [x] Rapporteer kwaliteitsproef eerlijk: welke abstracts beoordeeld, door wie, welke twijfelgevallen, model en topiccatalogusversie.
- [x] Lever een herhaalbaar startcommando en de Explorer-link. Definitieve omschakeling/live harvest pas na beoordeling van deze acceptatieresultaten.

## Voortgang — 3 november 2026

- [x] Taak 0–1: backup/herstel, migratie en upgrade naar Ricgraph 3.5 uitgevoerd; geen reharvest nodig.
- [x] Taak 2: expliciet harvestmanifest en betrouwbare invoercontrole.
- [x] Taak 3 technisch: lokale classificatie, oorspronkelijke fusie als standaard.
- [ ] Taak 3 inhoudelijk: beoordeling door gebruiker expliciet uitgesteld.
- [x] Taak 4: transactionele opslag van uitsluitend eigen topicrelaties.
- [x] Taak 5: hervatten, classificatiecache en afzonderlijke harvest-wrapper.
- [x] Taak 6 technisch: Explorer op 3035 met topiczoeken, AND-filter en DOI-details.
- [x] Taak 7 technisch: volledige suite 134 geslaagd; drie echte classificaties, herhaalrun zonder LLM, cacheherstel en echte HTTP-controles.
- [ ] Visuele browseracceptatie en productieve topicsuitrol nog niet uitgevoerd.

De vroegere sandboxblokkade is opgelost; die is niet meer actueel. Productie draait
Ricgraph 3.5 op 3030/7687. De topicsketen is uitsluitend in de aparte testomgeving
getest. Volledige heropbouw is met geïsoleerde testfixtures getest, niet door alle
geharveste testdata opnieuw te verwijderen. De harvest-wrapper is met lokale
harvestvormige commands getest, nog niet met een volledige externe harvest.

Implementatiecontracten: `run_pipeline` ontvangt expliciet een classificatiecache;
`GraphStore.replace_topics` ontvangt de volledige verwachte `ProcessingState`
(fingerprint plus revisie). De blueprint krijgt een queryprovider zodat de
bestaande Ricgraph-verbinding pas bij een request wordt gebruikt.
Zie aanpassingen 4–6 en `docs/operations.md` voor details en beperkingen.
