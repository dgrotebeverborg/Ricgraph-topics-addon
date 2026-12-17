# File workflow implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development to implement this plan task-by-task.

**Goal:** Build classify to a reviewable file and import exactly those results, with DOI/Pure-ID and local OpenAlex v2.
**Architecture:** New standalone input, artifact, classifier and import modules alongside the compatible existing run. Graph/Explorer get generic identity.
**Tech Stack:** Python, Neo4j, Flask; Torch/Transformers only on the classification path.
**Spec:** ../specs/2026-11-12-file-workflow-design.md

## Global Constraints

- Classify opens no database; import loads no model.
- No production topic writes during implementation validation.
- Atomic export without overwriting; validate the entire artifact before graph writes.
- Only explicit DOI/Pure-ID, no new item nodes or fuzzy matching.
- Review may change only decision/selected_topic_ids.

## Review Focus

- Review selection outside the candidates and tampered content: reject the entire file.
- Old file after a newer import: no rollback; the same import remains unchanged.
- Pure-ID without DOI: exact node, category, Explorer detail and cursor.
- NOT_CLASSIFIABLE versus skip: remove owned links versus change nothing at all.
- Swapped weights/catalog and empty metadata: fail closed and explicitly unclassifiable, respectively.

## Tasks and interfaces

### 1. Generic graph and Explorer (independent)
Files: identity.py, graph.py, explorer/*; tests/test_explorer.py, tests/integration/*.
- [x] Tests first for Pure-ID storage, ownership preservation, repetition, old artifact and Explorer.
- [x] get_state(value, name='DOI'); replace_topics accepts a generic record
  (name,value,category,source) alongside legacy AbstractRecord. Result supports
  topic_ids/fingerprint/method/model_digest and optional artifact_created_at/artifact_digest.
- [x] ProcessingState gets artifact_created_at='' and artifact_digest=''.
- [x] Storage compares category for generic records, preserves artifact provenance
  and rejects older artifact_created_at in the same transaction. Allow empty legacy
  dates to work without removing existing new dates.
- [x] Explorer retains publication(doi), adds item(name,value) and shows generic
  results with name/value/category/title/topics. No model on the browsing path.

### 2. Local OpenAlex v2 adapter (independent)
Files: openalex_classifier.py; tests/test_openalex_classifier.py; pyproject optional dependency.
- [x] Tests first for input format/truncation, catalog order/checksums,
  NOT_CLASSIFIABLE, score validation and no heavy imports at module import.
- [x] OpenAlexClassifier(model_dir, manifest_path, taxonomy_path, device='cuda')
  has metadata:dict and predict(title,abstract,venue='')->dict with status,
  candidates:[{id,name,description,score}], truncated:bool. At most three candidates;
  NOT_CLASSIFIABLE first means status not_classifiable and empty candidates.
- [x] Verify local weights and known release taxonomy; provenance contains
  method/model_digest, manifest/taxonomy hashes and preprocessing version.

### 3. Input, result file and import (root)
Files: transfer_inputs.py, artifacts.py, transfer.py, cli.py; tests/test_transfer*.py.
- [x] Tests first for source conflicts/priority, metadata linking/title-only,
  no-overwrite/integrity-preserving roundtrip, review selection, dry-run and no inference during import.
- [x] InputRecord(name,value,category,source,title,abstract,venue='') with explicit identity.
- [x] Classify creates artifact + Markdown; default one selected topic, decision include.
- [x] Import validates artifact, creates catalog from stored candidates, uses
  existing GraphStore CAS and source priority, reports errors/unchanged/skipped.
- [x] CLI classify/import alongside legacy run; clear error codes and logging.

### 4. Integration and user instructions
- [x] Full suite, live tests on 7695, real export of the 25 trial items.
- [x] Import dry-run on real production targets; fixture import only to testDB.
- [x] Verify model and graph independence; repeated import makes zero changes.
- [x] README + docs/history/changes/013-file-workflow.md with tested commands and sample manifest.
- [x] Review and fix significant findings, commit, integrate locally into the working branch.
