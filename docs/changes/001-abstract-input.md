# Aanpassing 1 — abstracts betrouwbaar inlezen en controleren

Datum: 3 november 2026. Onderdeel van taak 2 van het implementatieplan.

## Doel en aanleiding

De losse prototypes krijgen een gedeelde invoerlaag voor de topics-add-on.
Een volgende stap moet kunnen vertrouwen op één bruikbaar abstract per DOI.
Ricgraph 3.5 exporteert OpenAlex-abstracts als UTF-8-CSV met de kolommen
`NAME`, `CATEGORY`, `VALUE` en `ABSTRACT`. Deze wijziging sluit op die uitvoer aan.

De draaiende Ricgraph-installatie, de database, Explorer en bestaande scripts
worden door deze wijziging niet aangepast. Er worden geen topics geclassificeerd
of opgeslagen. Dit is de eerste zelfstandig installeerbare bouwsteen.

## Bestanden en verantwoordelijkheden

| Bestand | Wat is toegevoegd en waarom |
|---|---|
| `pyproject.toml` | Installeerbaar package `ricgraph-topics`, Python 3.11+, consolecommando en testconfiguratie. Geen runtimeafhankelijkheden in deze fase. |
| `src/ricgraph_topics/__init__.py` | Package zonder netwerk- of databaseacties bij import. |
| `src/ricgraph_topics/models.py` | Vaste gegevensstructuren voor een abstract, overgeslagen regel en batchresultaat. |
| `src/ricgraph_topics/inputs.py` | CSV- en manifestlezer, DOI-normalisatie, validatie, deduplicatie en conflictdetectie over alle bestanden samen. |
| `src/ricgraph_topics/config.py` | TOML-configuratie met paden voor de toekomstige cache en Ricgraph-ini; deze bestanden worden nu niet geopend of aangemaakt. |
| `src/ricgraph_topics/cli.py` | `ricgraph-topics run --dry-run`: invoer controleren en een JSON-rapport tonen. Zonder `--dry-run` volgt een expliciete fout, geen schijnbaar geslaagde verwerking. |
| `tests/test_inputs.py`, `tests/test_config.py`, `tests/test_cli.py` | Tests voor de invoerafspraken, configuratie en commandoregel vanuit een andere werkmap. |
| `tests/fixtures/abstracts.csv`, `examples/` | Synthetische voorbeelddata, voorbeeldmanifest en configuratie; geen echte abstracts of credentials. |
| `README.md`, dit wijzigingsverslag en het implementatieplan | Startinstructies, nieuwe status en uitleg van de gemaakte keuzes. |

## Gedrag vóór en na

Voorheen bestond er geen gedeeld invoercontract voor de nieuwe add-on. De oude
scripts houden hun bestaande gedrag. De nieuwe invoerlaag doet het volgende:

- `https://doi.org/10.1234/ABC`, `doi:10.1234/abc` en `10.1234/abc` worden
  dezelfde DOI. `http(s)://dx.doi.org/` wordt ook ondersteund. URL-encoding wordt
  alleen in DOI-URL's gedecodeerd; leestekens in een DOI worden behouden.
- Witruimte en regeleinden in abstracts worden tot enkele spaties teruggebracht.
  UTF-8, een eventuele BOM, komma's en gequote meerregelige velden worden gelezen.
- Identieke records voor dezelfde DOI worden samengevoegd, ook over CSV-bestanden
  heen. Het rapport telt hoeveel dubbelen zijn samengevoegd.
- Ontbrekende DOI, abstract of categorie, een onbruikbaar DOI-formaat of een
  andere `NAME` dan `DOI` levert een overgeslagen regel met reden op.
- Verschillende abstracts **of categorieën** voor dezelfde DOI stoppen de hele
  batch. De fout vermeldt DOI, bestanden en regelnummers; er wordt geen winnaar
  gekozen en geen gedeeltelijk resultaat teruggegeven.
- Ontbrekende/verkeerd gevormde CSV-kolommen, dubbele kolomnamen en kapotte CSV
  stoppen de batch. Extra unieke kolommen zijn toegestaan maar worden niet gebruikt.

Regelnummers in meldingen zijn logische CSV-recordnummers, inclusief de kop als
regel 1. Bij een meerregelig veld is dat niet hetzelfde als het fysieke tekstregelnummer.
DOI-validatie is een formaatcontrole, geen online controle of de DOI bestaat.

## Manifest en configuratie

`--input` wijst naar een JSON-manifest, niet rechtstreeks naar een CSV:

```json
{"source": "openalex", "files": ["abstracts-2026.csv"]}
```

Alleen `source=openalex` wordt geaccepteerd. Die controle gebeurt voordat CSV's
worden geopend. Paden in `files` worden relatief aan het manifest opgelost.
Dubbel opgenomen bestandspaden worden geweigerd. Er wordt nooit automatisch een
map doorzocht. `files: []` betekent een geldige lege batch, ook als er een oude
CSV naast ligt. Een expliciet vermeld maar ontbrekend bestand is een fout.

Het manifest is een verklaring van de aanleverende runner, geen zelfstandig
bewijs dat een harvest geslaagd is of een bestand vers is. De koppeling met de
huidige geslaagde harvest en een eigen uitvoermap wordt in de harvest-stap gebouwd.

Configuratie bevat in deze fase uitsluitend `[paths].cache_path` en
`[paths].ricgraph_ini`. Relatieve paden worden vanuit het TOML-bestand opgelost;
absolute paden zijn ook toegestaan. Onbekende of ontbrekende instellingen geven
een fout, zodat typefouten niet stilzwijgend een standaard kiezen. Modelinstellingen
komen bij de classificatiestap; `--reprocess` bij de verwerkingsstap.

## Uitproberen

Vanuit de repository, in een eigen omgeving voor de add-on:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/ricgraph-topics --help
.venv/bin/ricgraph-topics run \
  --config examples/topics.toml \
  --input examples/openalex-manifest.json \
  --dry-run
```

Het voorbeeld hoort `status: validation_only`, 3 gelezen regels, 1 geaccepteerd
record, 1 dubbel en 1 overgeslagen regel met `missing_doi` te rapporteren.
De DOI in dit voorbeeld is synthetisch; er worden geen publicaties opgehaald.
De CLI print geen abstractteksten of databasecredentials. Een geldige dry-run
geeft exitcode 0, ook met gerapporteerde overgeslagen regels; een conflict,
configuratiefout of ongeldige invoer geeft exitcode 2.

Voor Python-gebruik levert `read_abstract_csv(path)` een `InputBatch` terug.
De classifier kan later `batch.records` gebruiken. Dit wijkt bewust af van de
voorlopige `list[AbstractRecord]` in het plan: de batch bewaart ook de noodzakelijke
meldingen en aantallen, zodat overslaan niet onzichtbaar gebeurt.

## Verificatie en impact

Eerst zijn de invoer- en configuratietests uitgevoerd zonder implementatie:
27 tests faalden doordat het nieuwe package ontbrak. Na implementatie slaagden ze.
De CLI-tests faalden eerst op het ontbrekende commando. Een extra fouttest liet
zien dat een misvormde URL een parserexception gaf; die wordt nu als ongeldige
DOI gerapporteerd.

Definitieve controles:

- `python3 -m pytest -q`: **48 geslaagd, 2 overgeslagen**. De 35 nieuwe tests
  slagen; de bestaande unit-tests blijven groen. De twee database-integratietests
  zijn bewust niet ingeschakeld: deze wijziging benadert geen database.
- Installatie met `pip install -e .` in `.runtime/addon-venv` geslaagd.
  De eerste installatiepoging met uitgeschakelde build-isolatie miste setuptools
  in de lege omgeving; de normale installatie bouwde het package succesvol.
- Het daadwerkelijk geïnstalleerde `ricgraph-topics --help` en de voorbeeld-dry-run
  zijn vanuit `/tmp` uitgevoerd. Het resultaat was exact 3 gelezen, 1 geaccepteerd,
  1 dubbel en 1 overgeslagen record, met `status=validation_only`.
- Onafhankelijke code-review vond geen grote inhoudelijke problemen. Eén randgeval
  met een NUL-teken in een bestandspad is met twee eerst falende tests gereproduceerd
  en hersteld: ongeldige paden geven nu een validatiefout in plaats van een traceback.
- `git diff --check` geslaagd.

Er is geen wijziging aan de bestaande harvest, modelkeuze of graph. Het dry-run-
rapport zegt uitsluitend dat invoercontrole is uitgevoerd, niet dat classificatie
of verwerking gelukt is. De volgende wijziging sluit de classifier op deze records aan.
