# Ricgraph Topics gebruiken

## Status en installatie

De add-on werkt met Python 3.11+, Ollama, Neo4j en Ricgraph 3.5. De writer-lock
gebruikt Linux `fcntl`. De Explorer-hook ondersteunt expliciet Ricgraph 3.5.
De technische acceptatie draait op test-Neo4j 7695 en test-Explorer 3035.
Productie gebruikt Neo4j 7687 en Explorer 3030 en heeft geen topicsuitrol gekregen.

Vanuit deze repository:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
```

Gebruik een eigen TOML zoals `examples/topics.toml`. Paden daarin zijn relatief
aan het TOML-bestand. Wijs expliciet de gewenste Ricgraph-ini, OpenAlex-topiccatalogus,
SQLite-cache en embeddingcache aan. De catalogus en modellen moeten lokaal aanwezig
zijn; de runtimebestanden en credentials worden niet meegeleverd. Qwen is voorlopig
het ingestelde model; inhoudelijke vergelijking is nog open. Gebruik de werkelijke
lokale Ollama-modelnamen. Catalogusinhoud, modeldigests en classifierinstellingen
bepalen mede of bestaande classificaties nog geldig zijn.

## Batch en hervatten

Een manifest bevat uitsluitend de bestanden van de huidige harvest. Een enkelvoudige
bron kan `openalex` of `pure` zijn:

```json
{"source": "openalex", "files": ["openalex_abstracts.csv"]}
```

Voor een gecombineerde Pure/OpenAlex-run gebruik je het manifestformaat uit
[aanpassing 9](changes/009-pure-openalex-input.md). Pure heeft voorrang; OpenAlex vult
ontbrekende bruikbare Pure-abstracts aan. `conflicts: "skip"` sluit ambigue DOI's uit
beide bronnen uit; zonder die optie stopt invoercontrole bij een binnenbronconflict.
Gebruik voor volgende runs opnieuw de gezamenlijke invoer, zodat beide bronnen
beschikbaar zijn. De eerste run met bronprovenance herverwerkt oude bronloze
fingerprints eenmaal. `source_protected` betekent dat een OpenAlex-only run een
bestaand Pure-resultaat behoudt; voor reparatie daarvan is Pure-invoer nodig.

CSV-paden zijn relatief aan het manifest; `files: []` is een geldige lege batch.
Zie aanpassing 1 voor CSV-kolommen en normalisatie. Er wordt niet naar oude exports
gezocht. DOI's moeten al in Ricgraph bestaan.

```bash
.venv/bin/ricgraph-topics run --config /absoluut/topics.toml --input /absoluut/manifest.json --dry-run
.venv/bin/ricgraph-topics run --config /absoluut/topics.toml --input /absoluut/manifest.json
```

Herhaal hetzelfde commando na onderbreking. Graphstatus bepaalt wat voltooid is;
SQLite kan classificaties hergebruiken wanneer graphresultaten ontbreken. Maak een
backup van die cache als herberekening duur is. Verwijder of kopieer geen actieve
cache tijdens een run. `--reprocess` forceert nieuwe classificatie, ook bij dezelfde
fingerprint. Een model-, catalogus- of relevante instellingenwijziging invalideert
resultaten vanzelf. De standaardmethode is `original-fusion`.

JSON-status `complete`/`empty_batch` geeft exitcode 0; `partial_failure` geeft 1.
Invoer-/configuratiefouten geven een foutmelding en een niet-nul exitcode.
`model_calls` telt LLM-chat, niet metadata- of embeddingrequests. SQLite bevat
classificaties en evidence, geen volledige abstracts; behandel exports en logs
wel volgens de gebruikelijke lokale toegangsregels.

## Na een harvest

```bash
.venv/bin/python scripts/run_harvest_and_topics.py \
  --config /absoluut/topics.toml \
  --output-root /absoluut/harvest-runs \
  --abstract-glob 'openalex_abstracts*.csv' \
  -- /absoluut/ricgraph-venv/bin/python /absoluut/harvest_openalex_to_ricgraph.py
```

Voor een enkele Pure-harvest voeg je `--source pure` toe; laat `--abstract-glob`
dan weg voor het Pure-standaardpatroon. De wrapper voert één bron uit. Gebruik voor
een gepaarde harvest het gezamenlijke manifest nadat beide harvests voltooid zijn.

Voeg de eigen harvestargumenten toe. De wrapper maakt een verse werkmap; de
harvester moet zijn abstract-CSV's daarin schrijven. Gebruik absolute script- en
configuratiepaden voor het harvestcommand. Pas zo nodig het uitvoerpatroon expliciet
aan. Een command dat alleen elders bestanden schrijft levert hier een lege batch
op. Gebruik geen shelloperatoren in de argumentenlijst.

Elke run bewaart `harvest.log`, `topics.log`, `manifest.json` en `run-report.json`.
Bij een mislukte harvest worden topics niet gestart. Bij een geslaagde harvest en
mislukte topicsrun kan alleen de topics-CLI worden herhaald met dat runmanifest.
De wrapper is met lokale harvestvormige commands getest. De afzonderlijke lokale
2026-harvest en validatie met echte Pure-abstracts staan in [harvest-2026.md](harvest-2026.md);
de OpenAlex-cursorpaginering vereist een geldige API-sleutel.

## Explorer

Installeer dit package ook in de Python-omgeving van de gewenste Explorer en pas
daarna expliciet diens checkout aan:

```bash
/absoluut/explorer-venv/bin/python -m pip install -e /absoluut/ricgraph-topics-HUgrad-winter2025-2026
.venv/bin/python scripts/install_explorer_addon.py --ricgraph-root /absoluut/ricgraph-3.5
```

Herstart vervolgens die Explorer met zijn normale startcommando. Deze workspace
heeft een lokale teststarter; vanuit de repository:

```bash
.runtime/venv35/bin/python -u .runtime/start_explorer35.py
```

Start geen tweede proces als 3035 al bezet is. Stop het eigen voorgrondproces met
Ctrl-C, of stop alleen het geïdentificeerde testproces voordat je herstart. De
huidige pagina is <http://127.0.0.1:3035/topicspage/>. De starter en ini zijn lokale
runtimeconfiguratie, geen algemene Ricgraph-distributie.

Voor terugdraaien van de hook: stop die Explorer, vergelijk de huidige broncode
met `ricgraph_explorer.py.before-topics-addon`, herstel die backup als er geen
latere wijzigingen verloren gaan, en herstart. De graphdata blijven behouden.

## Eigen data en onderhoud

De eigenaar van eigen relaties is `_rt_owner=ricgraph-topics-addon/v1`. Verwijder
bij een expliciet gekozen opruimactie uitsluitend relaties met precies dat kenmerk,
in beide richtingen, en de bijbehorende eigen `_rt_*`-verwerkingsstatus. Verwijder
nooit DOI-nodes, gedeelde topicnodes of alle `LINKS_TO`-relaties. Eigen topiclabels,
metadata en constraints kunnen gedeeld worden door resterende eigen resultaten;
inspecteer die eerst. Maak vooraf een databasebackup. Een volgende run kan eigen
relaties weer uit de cache opbouwen. De normale runner ruimt geen gedeelde nodes op.

## Tests

```bash
.runtime/addon-venv/bin/python -m pytest -q
RICGRAPH_TEST_MIGRATION_DB=1 .runtime/addon-venv/bin/python -m pytest -q
```

De tweede opdracht vereist de voorbereide lokale testdatabase en backupmanifesten.
Integratietests bewaken testpoort en database-identiteit en ruimen eigen fixtures
op. Laat de integratietests niet parallel draaien: enkele synthetische topic-ID's
worden gedeeld. De verificatie op 3 november 2026: 134 tests geslaagd inclusief
live integratie; zonder opt-in: 123 geslaagd, 11 overgeslagen. De gebouwde wheel
bevat de configuratiemodule en Explorer-template. De betekenis van topics is hiermee niet inhoudelijk beoordeeld.
