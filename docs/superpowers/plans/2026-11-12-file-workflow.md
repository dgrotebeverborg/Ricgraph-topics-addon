# File workflow implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development to implement this plan task-by-task.

**Goal:** Bouw classify naar een controleerbaar bestand en import van precies die resultaten, met DOI/Pure-ID en lokale OpenAlex v2.
**Architecture:** Nieuwe zelfstandige invoer-, artifact-, classifier- en importmodules naast de compatibele bestaande run. Graph/Explorer krijgen generieke identiteit.
**Tech Stack:** Python, Neo4j, Flask; Torch/Transformers alleen op het classificatiepad.
**Spec:** ../specs/2026-11-12-file-workflow-design.md

## Global Constraints

- Classify opent geen database; import laadt geen model.
- Geen productietopicwrites tijdens implementatievalidatie.
- Atomische export zonder overschrijven; hele artifactvalidatie vóór graphwrites.
- Alleen expliciete DOI/Pure-ID, geen nieuwe itemnodes of fuzzy matching.
- Review mag alleen decision/selected_topic_ids wijzigen.

## Review Focus

- Reviewselectie buiten kandidaten en gemanipuleerde inhoud: weiger hele bestand.
- Oud bestand na nieuwere import: geen rollback; dezelfde import blijft ongewijzigd.
- Pure-ID zonder DOI: exacte node, categorie, Explorerdetail en cursor.
- NOT_CLASSIFIABLE versus skip: eigen links verwijderen versus geheel niets wijzigen.
- Gewichten/cataloog verwisseld en lege metadata: fail-closed respectievelijk expliciet onclassificeerbaar.

## Taken en interfaces

### 1. Generieke graph en Explorer (onafhankelijk)
Files: identity.py, graph.py, explorer/*; tests/test_explorer.py, tests/integration/*.
- [x] Tests eerst voor Pure-ID opslag, ownerbehoud, herhaling, oud artefact en Explorer.
- [x] get_state(value, name='DOI'); replace_topics accepteert generiek record
  (name,value,category,source) naast legacy AbstractRecord. Resultaat ondersteunt
  topic_ids/fingerprint/method/model_digest en optioneel artifact_created_at/artifact_digest.
- [x] ProcessingState krijgt artifact_created_at='' en artifact_digest=''.
- [x] Opslag vergelijkt categorie voor generieke records, bewaart artefactprovenance
  en weigert ouder artifact_created_at in dezelfde transactie. Laat lege legacy-
  datums werken zonder bestaande nieuwe datums te verwijderen.
- [x] Explorer behoudt publication(doi), voegt item(name,value) toe en toont generieke
  resultaten met name/value/category/title/topics. Geen model op browsepad.

### 2. Lokale OpenAlex v2-adapter (onafhankelijk)
Files: openalex_classifier.py; tests/test_openalex_classifier.py; pyproject optional dependency.
- [x] Tests eerst voor invoerformat/afkapping, catalogusvolgorde/checksums,
  NOT_CLASSIFIABLE, scorevalidatie en geen zware imports bij module-import.
- [x] OpenAlexClassifier(model_dir, manifest_path, taxonomy_path, device='cuda')
  heeft metadata:dict en predict(title,abstract,venue='')->dict met status,
  candidates:[{id,name,description,score}], truncated:bool. Max drie kandidaten;
  NOT_CLASSIFIABLE als eerste betekent status not_classifiable en lege candidates.
- [x] Verifieer lokale gewichten en bekende release-taxonomie; provenance bevat
  method/model_digest, manifest/taxonomy hashes en preprocessingversie.

### 3. Invoer, resultaatbestand en import (root)
Files: transfer_inputs.py, artifacts.py, transfer.py, cli.py; tests/test_transfer*.py.
- [x] Tests eerst voor bronconflicten/prioriteit, metadatakoppeling/titel-only,
  no-overwrite/integere roundtrip, reviewselectie, dry-run en geen inferentie bij import.
- [x] InputRecord(name,value,category,source,title,abstract,venue='') met expliciete identiteit.
- [x] Classify maakt artifact + Markdown; standaard één selected topic, decision include.
- [x] Import valideert artifact, maakt catalogus uit opgeslagen kandidaten, gebruikt
  bestaande GraphStore CAS en bronprioriteit, rapporteert fouten/unchanged/skipped.
- [x] CLI classify/import naast legacy run; duidelijke foutcodes en logging.

### 4. Integratie en gebruikersinstructies
- [x] Volledige suite, live tests op 7695, echte export van de 25 proefitems.
- [x] Import dry-run op echte productietargets; uitsluitend fixture-import naar testDB.
- [x] Model- en graphonafhankelijkheid verifiëren; importherhaling nul wijzigingen.
- [x] README + docs/changes/013-file-workflow.md met geteste opdrachten en samplemanifest.
- [x] Review en fix belangrijke bevindingen, commit, lokale integratie naar werkbranch.
