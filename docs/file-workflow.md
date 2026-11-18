# Topics: eerst een bestand, daarna importeren

Dit is de nieuwe werkwijze na een Pure/OpenAlex-harvest. De zelfstandige Python-package
maakt eerst JSON en Markdown. Classificeren opent geen Ricgraph-database.
Importeren leest uitsluitend het JSON-bestand en roept geen model aan.

## 1. Invoer kiezen

Maak een invoermanifest, bijvoorbeeld `input.json`:

```json
{
  "schema": "ricgraph-topics-input/v1",
  "sources": [
    {"source": "pure", "files": ["abstracts.csv"], "metadata_files": ["metadata.csv"]}
  ]
}
```

Paden zijn relatief aan het manifest. `source` is `pure` of `openalex`.
Abstract-CSV's hebben `NAME,VALUE,CATEGORY,ABSTRACT`; metadata-CSV's hebben
`NAME,VALUE,CATEGORY,TITLE` en eventueel `VENUE,URL_MAIN`.
Gebruik CSV-bestanden uit de harvest of maak een selectie in dit formaat.
Het script start zelf geen harvest en zoekt geen abstracts op internet.
Pure HTML wordt naar leesbare tekst omgezet; de invoertekst voor het model staat in het resultaat.

Identiteiten zijn `DOI`, `PURE_ID_RESOUT` (ook datasets/software) of
`PURE_ID_PRESS_MEDIA`. Pure-ID's moeten UUID's zijn. Personen en organisaties
worden niet geclassificeerd. De identiteit en categorie moeten bij import exact
bij een bestaande Ricgraph-node passen; er worden geen nieuwe onderzoeksitems gemaakt.
Bronkeuze bij dezelfde identiteit: Pure-abstract, OpenAlex-abstract,
Pure met alleen titel, OpenAlex met alleen titel. Conflicterende dubbele bronrecords
worden geweigerd. Een titel zonder abstract kan worden geclassificeerd, maar biedt minder context.

## 2. Classificeren naar bestanden

Na installatie van de package (`python -m pip install -e '.[openalex]'`):

```bash
python -m ricgraph_topics.cli classify \
  --input input.json \
  --model-dir /pad/naar/topic-classifier-v2 \
  --model-manifest /pad/naar/models/MANIFEST.json \
  --taxonomy /pad/naar/data/topics/topics.json \
  --threshold 0.10 --max-topics 4 \
  --output results/run-001.json
```

Dit gebruikt de lokaal opgeslagen OpenAlex v2-topicclassifier. Gewichten en taxonomie
worden op hun hashes gecontroleerd. De bestanden moeten vooraf aanwezig zijn;
deze opdracht downloadt ze niet. Standaard wordt CUDA gebruikt; `--device cpu` is mogelijk.
De huidige lokale modelomgeving staat hieronder. Deze classifier gebruikt geen Ollama.

Er ontstaan `run-001.json` en `run-001.md` (of een eigen Markdown-pad via `--review`).
Bestaande uitvoer wordt geweigerd: kies per run een nieuwe naam. Elke classificatierun
rekent opnieuw; deze nieuwe route heeft nog geen cache om ongewijzigde invoer over te slaan.
Voortgang gaat naar stderr; het eindrapport als JSON naar stdout.

Het model krijgt titel, abstract (maximaal 4.000 tekens) en venue; daarna volgt
tokenafkapping op 384 tokens. Het resultaat bewaart maximaal vier topic-kandidaten en
informatie over afkapping. Dit zijn alternatieven voor het primaire topic, geen
onafhankelijk bevestigde neventopics. Standaard worden kandidaten met score
**strikt groter dan 0,10** geselecteerd, met maximaal vier topics. Precies 0,10
valt af. Er wordt niet aangevuld tot vier en er is geen terugval naar het hoofdtopic
als geen score boven de drempel komt. `--threshold` accepteert een eindig getal tussen
0 en 1; `--max-topics` een geheel getal van 1 tot 4. De regel wordt in de JSON-provenance
bewaard. Dit is een praktische selectieregel, geen garantie op inhoudelijke kwaliteit.
Een modeluitkomst met `not_classifiable` blijft zonder kandidaten en selectie.

Oudere resultaatbestanden met maximaal drie kandidaten en alleen het hoofdtopic
als selectie blijven leesbaar en importeerbaar; import past geen nieuwe selectieregel toe.
Let op: een lege selectie met `include` verwijdert bij import bestaande eigen topics.
Gebruik `skip` om die toekenningen te behouden.

## 3. Eventueel controleren

Lees het Markdown-bestand: per item staan identiteit, bronlink indien aangeleverd,
titel, abstract en kandidaten met scores. Maak eventueel een kopie van JSON voor review.
Alleen deze velden per record zijn aanpasbaar:

```json
"decision": "include",
"selected_topic_ids": ["https://openalex.org/T11653"]
```

- `include`: importeer de geselecteerde kandidaten.
- `skip`: laat dit item in Ricgraph volledig ongemoeid.
- Selecties moeten uit de kandidaten van dit item komen; een lege selectie verwijdert
  bestaande topictoekenningen van deze add-on voor dit item.
- `not_classifiable` heeft geen kandidaten. Met `include` worden dus bestaande eigen
  toekenningen verwijderd; gebruik `skip` om ze te behouden.

Controle is optioneel. Aanpassingen in Markdown hebben geen effect op import.
Overige JSON-inhoud is met een integriteitshash beschermd tegen onbedoeld wijzigen;
dit is geen digitale handtekening. Bewaar model- en invoergegevens ongewijzigd.

## 4. Import eerst controleren, daarna uitvoeren

```bash
python -m ricgraph_topics.cli import \
  --input results/run-001.json --ricgraph-ini /pad/naar/ricgraph.ini --dry-run

python -m ricgraph_topics.cli import \
  --input results/run-001.json --ricgraph-ini /pad/naar/ricgraph.ini
```

`--dry-run` leest de database en meldt onder andere `would_write`, `skipped` en
`failed`; het schrijft niets. Zonder die optie wordt per item transactioneel geschreven.
Het gehele bestand wordt vooraf gevalideerd; databasefouten per item kunnen wel een
gedeeltelijke import geven (`partial_failure`, exitcode 1). Bekijk daarom het rapport.
Een herhaling van exact dezelfde succesvolle import verandert niets. Een oudere export
mag geen nieuwere import terugdraaien. Bestaande Pure-toekenningen worden beschermd
tegen vervanging door OpenAlex-invoer. Alleen relaties van deze add-on worden vervangen.

De bestaande Topics-pagina in de Explorer kan deze toekenningen tonen, inclusief
items met Pure-ID zonder DOI. De Explorer moet met de add-on-integratie zijn gestart;
herstart een reeds draaiende Explorer na een code-update. Voor de integratieconfiguratie
zie [operations.md](operations.md). Het bestaande commando `run` is de legacy-route:
dat classificeert en schrijft direct, zonder deze bestandsstap.

## Deze computer: geteste opdrachten

Voer uit vanuit de hoofdmap `ricgraph-topics-HUgrad-winter2025-2026`.
De proefinvoer bevat 25 items uit de eerdere selectie; voor een andere selectie
maak je een nieuw invoermanifest met bijbehorende CSV-bestanden.

```bash
PYTHONPATH=src .runtime/multitype-20261111/model-runtime/bin/python -m ricgraph_topics.cli classify \
  --input .runtime/file-workflow-20261112/input.json \
  --model-dir .runtime/multitype-20261111/openalex-classifier/weights/topic-classifier-v2 \
  --model-manifest .runtime/multitype-20261111/openalex-classifier/v2/models/MANIFEST.json \
  --taxonomy .runtime/multitype-20261111/openalex-classifier/v2/data/topics/topics.json \
  --output .runtime/file-workflow-20261112/results-next.json

PYTHONPATH=src .runtime/addon-venv/bin/python -m ricgraph_topics.cli import \
  --input .runtime/file-workflow-20261112/results-reviewed.json \
  --ricgraph-ini /home/david/ricgraph_venv/ricgraph.ini --dry-run
```

De al uitgevoerde proef staat in `.runtime/file-workflow-20261112/results.md` en
`results.json`. In `results-reviewed.json` is uitsluitend één item met een afwijkende
Ricgraph-categorie op `skip` gezet. Dit is geen inhoudelijke goedkeuring van de topics.
De gecontroleerde importproef geeft 24 mogelijke writes, 1 skip, 0 fouten en 0 writes.
Voor daadwerkelijke import gebruik je hetzelfde commando zonder `--dry-run`.
