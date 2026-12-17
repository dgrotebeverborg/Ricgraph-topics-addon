# Multitype Topics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Test locally whether OpenAlex v2 can classify real Pure publications, datasets, software and media, and document the necessary addon extension.

**Architecture:** First run a separate evaluation using upstream model code and real harvest output. Keep the existing classifier and production topics intact. Use the findings to specify generic identity and an interchangeable classifier in the addon.

**Tech Stack:** Python, Ricgraph 3.5/Pure READ API, Neo4j, PyTorch/Transformers, OpenAlex v2.

**Spec:** [Design](../specs/2026-11-11-multitype-topics-design.md).

## Global Constraints

- --empty_ricgraph no; no full person/organization directory harvest.
- No production topic changes during the feasibility trial.
- Local classification; no automatic cloud upload.
- No fuzzy title matching, fabricated descriptions or replacement records for shortfalls.
- Original texts, source provenance and model versions remain reproducibly preserved.

## Review Focus

- Software through two endpoints: select by category, do not count an endpoint as a type.
- Pure-ID without DOI: compare exact name/value and category with the graph.
- Title without description: report separately; add nothing.
- Model truncation at 384 tokens: record affected records.
- Second/third topic with a low score: report as an alternative primary topic.

### 1. Check upstream and local baseline

- [x] Read model code, input format, licenses and download manifest; pin commit.
- [x] Record GPU/RAM and existing addon limitations.
- [x] Reproduce upstream evaluation from stored predictions; distinguish this
  explicitly from an inference run of our own.

### 2. Bounded harvest and input trial

**Files:** private `.runtime/multitype-20261111/`; upstream `harvest_pure_to_ricgraph.py`.

- [x] Create an execution copy with only datasets/media, configured limit 200 per
  endpoint, media year 2026. Preserve script diff/hash and exit code. Actual retrieval:
  245 datasets and 500 media records, due to upstream pagination of 500.
- [x] Use the existing 2026 research-output harvest for publications/software;
  perform a targeted additional harvest if software is missing.
- [x] Select at most ten per type in a fixed order and log text coverage:
  10 publications, 4 datasets, 1 software title without description and 10 media items.
- [x] Check unique graph targets with name, value and category: 25 unique
  identities, 24 with the same category. One article/review mismatch.

### 3. Local model trial

**Files:** upstream `v2/student/infer.py`, `model.py`, `models/MANIFEST.json`;
private input, predictions and runtime report.

- [ ] Download the weights with SHA256 verification into a separate directory.
- [x] Use a separate Python environment; do not change the addon venv.
  Read-only reuse of global PyTorch 2.11.0+cu130; Transformers 4.57.6
  only in the runtime venv. A small random Qwen3 architecture
  runs on CUDA; this is not a test of the real model weights or quality.
- [ ] Start batch 1 on GPU; first test a few records, then the four groups.
- [ ] Measure duration/memory, truncation and NOT_CLASSIFIABLE; repeat a few records.
- [ ] If the trial succeeds, run the same hundred earlier publications and
  report primary-topic agreement with OpenAlex without labeling it accuracy.

### 4. Assessment and decision

**Files:** `docs/history/changes/012-multitype-feasibility.md`, private `review.md` and `summary.json`.

- [ ] Record real examples, topics and substantive AI assessment per type.
- [ ] Describe which tests actually pass and which cannot be run.
- [ ] Add user steps and remaining limitations; commit only small
  documentation files, no model weights, API keys or full harvest data.

### 5. Product extension after measured results (do not execute in the trial yet)

**Files:** `models.py`, `inputs.py`, `config.py`, `pipeline.py`, `cache.py`, `graph.py`,
`explorer/queries.py`, `explorer/views.py` and corresponding tests under `tests/`.

- [ ] Define generic identity and version the manifest with backwards-compatible DOI input.
- [ ] Write tests for Pure-ID resolution, duplicate identities, source conflicts and missing text.
- [ ] Add OpenAlex-v2 as a separate classifier with an immutable model/catalog fingerprint.
- [ ] Test cache reuse, changed text, NOT_CLASSIFIABLE and transactional replacement.
- [ ] Adapt Explorer for generic items, links and filtering by type.
- [ ] Test the chain on the separate database; document any rollout separately.
