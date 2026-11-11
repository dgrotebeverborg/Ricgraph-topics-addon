# Multitype Topics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Toets lokaal of OpenAlex v2 echte Pure-publicaties, datasets, software en media kan classificeren en leg de benodigde addon-uitbreiding vast.

**Architecture:** Voer eerst een afzonderlijke evaluatie uit met upstream-modelcode en echte harvestuitvoer. Houd de bestaande classifier en productietopics intact. Gebruik de bevindingen om generieke identiteit en een verwisselbare classifier in de addon te specificeren.

**Tech Stack:** Python, Ricgraph 3.5/Pure READ API, Neo4j, PyTorch/Transformers, OpenAlex v2.

**Spec:** [Ontwerp](../specs/2026-11-11-multitype-topics-design.md).

## Global Constraints

- --empty_ricgraph no; geen volledige personen-/organisatiedirectoryharvest.
- Geen productietopicwijzigingen tijdens de haalbaarheidsproef.
- Lokale classificatie; geen automatische cloud-upload.
- Geen fuzzy titelmatch, verzonnen beschrijving of vervangende records bij tekorten.
- Originele teksten, bronherkomst en modelversies blijven reproduceerbaar bewaard.

## Review Focus

- Software via twee endpoints: selecteer op categorie, tel endpoint niet als type.
- Pure-ID zonder DOI: vergelijk exacte name/value en categorie met de graph.
- Titel zonder beschrijving: rapporteer apart; vul niets aan.
- Modelafkapping op 384 tokens: registreer getroffen records.
- Tweede/derde topic met lage score: rapporteer als alternatief hoofdtopic.

### 1. Upstream en lokale uitgangssituatie controleren

- [x] Lees modelcode, inputformaat, licenties en downloadmanifest; pin commit.
- [x] Leg GPU/RAM en bestaande addonbeperkingen vast.
- [x] Reproduceer upstream-evaluatie uit opgeslagen voorspellingen; onderscheid dit
  nadrukkelijk van een eigen inferentierun.

### 2. Begrensde harvest en invoerproef

**Files:** private `.runtime/multitype-20261111/`; upstream `harvest_pure_to_ricgraph.py`.

- [x] Maak uitvoeringskopie met alleen datasets/media, ingestelde grens 200 per
  endpoint, mediajaar 2026. Bewaar scriptdiff/hash en exitcode. Werkelijk opgehaald:
  245 datasets en 500 mediarecords, door upstream-paginering van 500.
- [x] Gebruik bestaande 2026 research-outputharvest voor publicaties/software;
  harvest gericht aanvullend als software ontbreekt.
- [x] Selecteer maximaal tien per type met vaste volgorde en log tekstdekking:
  10 publicaties, 4 datasets, 1 softwaretitel zonder beschrijving en 10 media-items.
- [x] Controleer unieke graph-targets met naam, waarde en categorie: 25 unieke
  identiteiten, waarvan 24 met dezelfde categorie. Eén artikel/review-verschil.

### 3. Lokale modelproef

**Files:** upstream `v2/student/infer.py`, `model.py`, `models/MANIFEST.json`;
private invoer, voorspellingen en runtime-rapport.

- [ ] Download de gewichten met SHA256-controle in een afzonderlijke map.
- [x] Gebruik een afzonderlijke Python-omgeving; wijzig de addon-venv niet.
  Read-only hergebruik van globale PyTorch 2.11.0+cu130; Transformers 4.57.6
  uitsluitend in de runtime-venv. Een kleine willekeurige Qwen3-architectuur
  draait op CUDA; dit is geen test van de echte modelgewichten of kwaliteit.
- [ ] Start batch 1 op GPU; test eerst enkele records en dan de vier groepen.
- [ ] Meet duur/geheugen, afkapping en NOT_CLASSIFIABLE; herhaal enkele records.
- [ ] Draai bij succesvolle proef dezelfde honderd eerdere publicaties en
  rapporteer primaire-topicovereenkomst met OpenAlex zonder die als accuracy te labelen.

### 4. Beoordeling en besluit

**Files:** `docs/changes/012-multitype-feasibility.md`, private `review.md` en `summary.json`.

- [ ] Leg per type echte voorbeelden, topics en inhoudelijk AI-oordeel vast.
- [ ] Beschrijf welke tests daadwerkelijk slagen en welke niet uitvoerbaar zijn.
- [ ] Voeg gebruikersstappen en resterende beperkingen toe; commit alleen kleine
  documentatie, geen modelgewichten, API-sleutels of volledige harvestdata.

### 5. Productuitbreiding na meetresultaten (nog niet uitvoeren in de proef)

**Files:** `models.py`, `inputs.py`, `config.py`, `pipeline.py`, `cache.py`, `graph.py`,
`explorer/queries.py`, `explorer/views.py` en bijbehorende tests onder `tests/`.

- [ ] Definieer generieke identiteit en versieer het manifest met backwards-compatible DOI-invoer.
- [ ] Schrijf tests voor Pure-ID-resolutie, dubbele identiteiten, bronconflicten en ontbrekende tekst.
- [ ] Voeg OpenAlex-v2 als aparte classifier toe met immutable model/catalogusfingerprint.
- [ ] Test cacheherhaling, gewijzigde tekst, NOT_CLASSIFIABLE en transactionele vervanging.
- [ ] Pas Explorer aan voor generieke items, links en filteren op type.
- [ ] Test de keten op de aparte database; documenteer een eventuele uitrol afzonderlijk.
