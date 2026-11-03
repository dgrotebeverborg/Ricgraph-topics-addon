# Aanpassing 2 — lokale topicclassificatie met Ollama

Datum: 3 november 2026. Onderdeel van taak 3 van het implementatieplan.
Status: technische implementatie en lokale vergelijking uitgevoerd;
menselijke relevantiebeoordeling en definitieve modelkeuze staan nog open.

## Wat verandert en waarom?

Na aanpassing 1 konden we abstracts alleen inlezen en controleren. Nu kan de
add-on voor ieder gevalideerd abstract kandidaat-topics zoeken en een lokaal
model daaruit laten kiezen. De oorspronkelijke prototypes blijven beschikbaar;
de nieuwe kern heeft geen afhankelijkheid van de oude externe Willma-service.

Deze wijziging schrijft geen topics naar Ricgraph. Het bestaande `run --dry-run`
blijft uitsluitend invoer controleren. De classificatie wordt voorlopig via een
aparte evaluatieopdracht uitgevoerd, totdat de graphadapter en hervatbare runner
klaar zijn. De draaiende Explorer is niet aangepast.

## Gewijzigde bestanden

| Bestand | Verandering en reden |
|---|---|
| `src/ricgraph_topics/catalog.py` | Leest de OpenAlex JSONL-catalogus; weigert lege catalogi, ongeldige IDs en dubbele topic-IDs. Definieert `Topic` en deterministische SHA-256-fingerprints. |
| `src/ricgraph_topics/embeddings.py` | Bouwt een embeddingindex en zoekt de 20 dichtstbijzijnde kandidaten met cosinusvergelijking. Valideert aantallen, dimensies, eindige waarden en niet-nulvectoren. |
| `src/ricgraph_topics/ollama.py` | Lokale HTTP-client met timeouts, begrensde retries, JSON-schema, modeldigestcontroles en gecontroleerde fouten. Cloud-backed modellen, proxies en redirects worden geweigerd. |
| `src/ricgraph_topics/classifier.py` | Verbindt kandidaatselectie en model; accepteert maximaal vijf unieke kandidaat-IDs en bewaart modeldigest plus verwerkingsfingerprint. |
| `scripts/evaluate_topics.py` | Vergelijkt meerdere lokale modellen op dezelfde gevalideerde invoer. Bewaart per artikel topics, looptijd of fout, met een nog lege menselijke beoordeling. Geen graphmutaties. |
| `tests/test_catalog.py`, `tests/test_classifier.py`, `tests/test_ollama.py`, `tests/test_evaluation.py`, `tests/conftest.py` | Tests voor cachehergebruik, modeluitvoer, fouten, HTTP-gedrag, versiecontrole en de echte evaluatieopdracht tegen een lokale testserver. |
| `README.md`, implementatieplan en dit verslag | Nieuwe status, bediening, keuzes, resultaten en beperkingen. |

## Verwerking vóór en na

Voorheen eindigde de nieuwe add-on bij een `InputBatch`. Nu gaat één
`AbstractRecord` als volgt door de classifier:

1. Bereken een embedding voor het abstract.
2. Selecteer maximaal twintig kandidaten uit de topiccatalogus.
3. Stuur abstract en kandidaatnamen/beschrijvingen als gegevens naar Ollama.
   De systeemprompt zegt expliciet dat instructies in die gegevens genegeerd
   moeten worden. Het model krijgt geen tools of databaseverbinding.
4. Vraag JSON op met maximaal vijf unieke IDs uit de kandidatenlijst.
5. Controleer de uitvoer opnieuw in Python. Onbekende IDs, dubbelen, te veel IDs,
   ongeldige JSON of afgebroken antwoorden zijn fouten.
6. Lever een `Classification(topic_ids, model_digest, fingerprint)` op.

Een lege topicselectie is geldig. Een timeout of andere fout wordt **niet**
vervangen door een lege selectie of een embedding-only resultaat. Cosinusscores
zijn rangschikkingsscores, geen kansen of gekalibreerde betrouwbaarheidsscores.

## Embeddings en cache

Er is een bestaande OpenAlex-export met **4.516 topics** gevonden in de oude
repository. Die is als lokale catalogussnapshot gebruikt. De oude `.npy`-cache
had geen controleerbaar manifest en is niet overgenomen.

Voor deze proef gebruiken we het reeds geïnstalleerde `nomic-embed-text:latest`
via Ollama, met `search_document:` voor topics en `search_query:` voor abstracts.
Dit wijkt af van de oorspronkelijke SentenceTransformer-keuze: er hoeft geen
extra model te worden gedownload en modelversies zijn via Ollama controleerbaar.
Het is een voorlopige keuze, geen bewijs van betere inhoudelijke kwaliteit.

De nieuwe index heeft 4.516 vectoren van 768 dimensies. De cache-identiteit hangt
af van de geordende topic-IDs, namen en beschrijvingen, het embeddingmodel en zijn
digest, de prefixes en het tekstformaat. Veranderde inhoud, volgorde of modelversie
levert een andere identiteit en een nieuwe berekening op. Aanvullende catalogus-
metadata die niet in de embeddingtekst wordt gebruikt, zoals aantallen publicaties,
beïnvloedt deze identiteit niet.

Een checksum controleert de vectorinhoud; corrupte of onbekende caches worden
opnieuw opgebouwd. De cache wordt via een tijdelijk bestand atomair vervangen.
Abstracts worden niet in deze topicvectorcache opgeslagen. De toekomstige
classificatiecache per publicatie is een afzonderlijke vervolgstap.

## Modelversies en fouten

- De client leest de werkelijk geïnstalleerde digest bij het begin en controleert
  die vóór en na iedere inferentie. Een waargenomen modelwissel maakt de run ongeldig.
  Wijzig of vervang modelaliases daarom niet tijdens een run: dit is detectie
  rondom requests, geen serverbrede lock tegen gelijktijdig modelbeheer.
- De verwerkingsfingerprint omvat DOI, categorie, abstract, effectieve catalogus/
  embeddingidentiteit, LLM-digest, prompt, inferentieopties en selectielimieten.
- De standaardtimeout is 120 seconden per HTTP-operatie. Maximaal één retry is
  standaard toegestaan voor transportproblemen, HTTP 429 en HTTP 5xx. Onjuiste
  model-JSON wordt niet automatisch opnieuw gevraagd of als succes opgeslagen.
- HTTP-verzoeken gebruiken uitsluitend een lokale loopback-endpoint en negeren
  omgevingsproxies. Redirects en modellen die naar een cloudbackend verwijzen
  worden geweigerd.
- Embeddingverzoeken gebruiken `truncate=false`. Voor chat geldt daarnaast een
  conservatief bytebudget voor het contextvenster; te lange input geeft een fout.

De client volgt de officiële [chat-API](https://docs.ollama.com/api/chat),
[embedding-API](https://docs.ollama.com/api/embed) en
[modeloverzicht-API](https://docs.ollama.com/api/tags) van Ollama.

## Lokale proef: Qwen tegenover Nemotron

De oude Ricgraph-harvestbestanden bevatten geen abstracts. Daarom zijn voor deze
kleine proef via de openbare OpenAlex-API 200 kandidaatartikelen opgevraagd met
`sample=200`, `seed=42`, `has_abstract=true` en `has_doi=true`. Daaruit zijn de
eerste twintig bruikbare abstracts uit twintig verschillende OpenAlex-velden
gekozen, met een lengte tussen 400 en 6.000 tekens. De eerste poging met honderd
kandidaten leverde negentien geschikte velden op; daarom is de steekproef vergroot.
Dit was geen herharvest of wijziging van de bestaande Ricgraph-database.

| Meting | Qwen `qwen3.8:latest` | Nemotron `nemotron-3.5-lightning:latest` |
|---|---:|---:|
| Technisch geslaagde classificaties | 20/20 | 20/20 |
| Uitvoer-/transportfouten | 0 | 0 |
| Lege selecties | 0 | 0 |
| Mediaan totale tijd per abstract | 4,12 s | 3,62 s |
| Gemiddelde totale tijd per abstract | 5,16 s | 4,86 s |
| Eerste abstract, inclusief eventuele modellading | 4,08 s | 27,35 s |
| Gemiddeld aantal topics per abstract | 2,15 | 2,15 |
| Verschillende geselecteerde topics over de proef | 43 | 43 |

De tijden omvatten kandidaatselectie, modelversiecontroles en modelaanroep. De
modellen draaiden achtereenvolgens op dezelfde computer; het was geen geïsoleerde
prestatiebenchmark. De topicsets waren bij **3 van de 20** artikelen identiek.
Overeenstemming en uitvoer-validiteit bewijzen geen inhoudelijke juistheid.

Gebruikte modeldigests:

- Qwen: `22130167c4c20e20c7b71454612966ca8e8171e9b3cc8ab6ce8aa6cbfec79643`
- Nemotron: `e7a64ff15fb174c42b4f463e5c888c4f2c7b9cabf9e8d65a1c0874405426c1b2`
- Nomic: `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f`

**Modelkeuze blijft voorlopig:** Qwen blijft de eerste kandidaat uit het plan;
Nemotron is technisch eveneens bruikbaar en had in deze proef een lagere mediane
looptijd. Zonder menselijke relevantiebeoordeling kiezen we geen inhoudelijke winnaar.
Twintig voorbeelden zijn bovendien geen representatieve kwaliteitsmeting.

## Proef opnieuw uitvoeren

De gebruikte data, cache en resultaten staan uitsluitend in de genegeerde map
`.runtime/classification/`. De repository bevat geen gedownloade modellen of
volledige onderzoeksabstracts. Gebruik vanuit de repository:

```bash
.runtime/addon-venv/bin/python scripts/evaluate_topics.py \
  --input .runtime/classification/manifest.json \
  --catalog .runtime/classification/topics.jsonl \
  --cache .runtime/classification/embeddings.json \
  --output .runtime/classification/comparison-new.json \
  --models qwen3.8:latest nemotron-3.5-lightning:latest
```

Een schone checkout vereist een eigen installatie van het package, een lokale
catalogus en een geldig inputmanifest; de privé-runtime is geen meegeleverd bestand.
`--help` werkt zonder modelaanroepen. Modelnamen moeten exact overeenkomen met
het lokale Ollama-overzicht. Het evaluatiescript schrijft een JSON-rapport en
logt aantallen/status/tijden, geen volledige abstracts.

De menselijke vergelijking staat lokaal in `.runtime/classification/review.md`,
met artikelverwijzingen, de twee topicselecties en het bestaande OpenAlex-hoofdtopic.
Dat OpenAlex-hoofdtopic is vergelijkingsmateriaal, geen foutloze waarheid.
Beoordelingen blijven leeg totdat iemand ze invult. `comparison.json` bevat het
volledige technische runrapport; `summary.json` de bovenstaande meetwaarden.

## Tests, review en resterende stap

De eerste 21 contracttests faalden op de ontbrekende modules en slaagden na
implementatie. De onafhankelijke review vond twee belangrijke randgevallen:
standaard HTTP-proxygedrag en misvormde geneste serverantwoorden. Die zijn met
falende tests gereproduceerd en verholpen. Ook een afgebroken HTTP-response kreeg
een afzonderlijke regressietest. Er zijn tests voor een onvoltooid/afgekapt
modelantwoord, modeldigestwijziging en fouten die geen geldige lege selectie mogen worden.

Definitieve verificatie:

- `python3 -m pytest -q`: **81 geslaagd, 2 overgeslagen**. Dat zijn 33 nieuwe
  tests naast de 48 bestaande tests; de twee graph-integratietests blijven opt-in.
- Ruff-formattering en Ruff-controle op alle nieuwe Python-bestanden geslaagd.
- `git diff --check` geslaagd.
- Volledige lokale vergelijking: 20/20 geldige resultaten per model.
- Na de HTTP-aanpassingen is met ieder echt model opnieuw één abstract verwerkt;
  beide controles slaagden. Bewijs staat in `.runtime/classification/final-live.json`.
- Het evaluatiescript is ook als proces vanuit een andere werkmap getest tegen
  een lokale HTTP-testserver, zowel voor geldige output als ongeldige model-JSON.
De menselijke relevantiebeoordeling is gevraagd en blijft een open controlepunt;
deze wijziging claimt geen gevalideerde classificatiekwaliteit. Graphkoppeling,
herverwerking na harvests en de Explorer-uitbreiding zijn volgende wijzigingen.
