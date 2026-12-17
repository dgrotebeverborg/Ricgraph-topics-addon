# Ricgraph Topics Add-on Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the existing Ricgraph 3.1 to 3.5 while preserving harvested data, then provide a repeatable topics step after harvests and a working Topics page.

**Architecture:** A separate Python package processes harvest abstracts through local Ollama and official OpenAlex topics. A graph adapter writes results and processing state atomically; Explorer reads these results without model calls. The upgrade was tested on a separate 3.5 environment and database; the existing installation was then converted while preserving data.

**Tech Stack:** Python, Ricgraph 3.5, Neo4j Python driver, SQLite, Ollama HTTP API, sentence-transformers, NumPy, Flask/Connexion, pytest.

**Spec:** `../specs/2026-11-03-ricgraph-topics-addon-design.md`

## Global Constraints

- People and organizations are outside scope.
- The first version uses only OpenAlex as an abstract source.
- The existing Ricgraph 3.1 installation remains available as a fallback during preparation; the ultimate goal is to switch to 3.5 while preserving data.
- The first version supports Neo4j; Memgraph compatibility is not promised.
- No full texts in the graph.
- No automatic fallback stored as successful LLM classification.
- No model calls while browsing.
- Credentials remain in ignored local configuration.
- No automatic deletion of old installations/data.
- No writes to the existing database during development; verify the test database is distinct before each integration run.
- Execution by the main agent, step by step; track results and any blockers here.

## Review Focus

- Conflicting abstracts for one DOI must not get an arbitrary winner: task 2.
- A model alias with a new digest or a topic catalog with a different order must trigger reprocessing: task 3/5.
- A crash between graph commit and reporting must not cause duplicate processing: task 4/5.
- Shared topics/relationships from other sources must survive reclassification: task 4.
- A topic name with HTML and overlapping pagination must not break Explorer: task 6.
- A full graph rebuild must not cause unnecessary reclassification; an empty harvest must not read an old abstract CSV: task 5.

## Work order and checkpoints

0. Live inventory, restorable backup and migration analysis of the existing graph.
1. Isolated Ricgraph 3.5 environment and trial on a restored database copy.
2. Reusable input and configuration.
3. Local classification and model comparison.
4. Safe graph mutations.
5. Resumable processing after harvest.
6. Topics in Explorer.
7. Complete chain, operations instructions and delivery.

After each task: targeted tests, status update and a separate commit in the
add-on repository if Git writes are allowed. A failed check remains
visible; do not mark a subsequent dependent task as successful.

### Task 0: Preserve data during upgrade

**Files:** `scripts/migration/audit_ricgraph.py`, `tests/test_migration_audit.py`,
`docs/migration-3.1-to-3.5.md`; private snapshots/configuration only in `.runtime/`.

- [x] Inventory live Neo4j version, counts, labels, types, schema and custom properties using read-only queries.
- [x] Identify the actual Neo4j instance and create a consistent, restorable backup; a live file copy is insufficient.
- [x] Restore the backup to a separate instance; verify all nodes/relationships and non-Ricgraph data.
- [x] Create a tested migration with preflight conflict checks for identifiers/_key, labels, URL lists and unknown new properties; preserve all custom data.
- [x] Test 3.5 Explorer on the migrated copy and compare counts and targeted samples.
- [x] Switch the existing installation only after a successful trial, with a fallback path and preservation of source data. No reharvest of external sources as the default route.

### Task 1: Isolated 3.5 environment

**Files:** new sibling checkout `../ricgraph-3.5/`; locally ignored `.runtime/`;
`.runtime/start_explorer35.py`, `docs/migration-3.1-to-3.5.md`, `.gitignore`.

**Interfaces:** Explorer `http://127.0.0.1:3035`; Neo4j test endpoint
`bolt://127.0.0.1:7695`; configuration path and test database identity are made
available to subsequent tasks through `.runtime/test-db.json` and `.runtime/venv35/ricgraph.ini`; no passwords in docs.

- [x] Verify tag v3.5 and create an independent checkout/venv in the workspace (including connexion/unidecode; working 3.5 installation).
- [x] Check available database runtime and free ports. Investigate the Podman sandbox error without changing the existing instance.
- [x] If containers are unavailable: use local Neo4j 2025.03.0 binaries with Java 21 and their own HOME/CONF/data/logs inside `.runtime/`; do not change system configuration.
- [x] Create a separate test database with its own data storage; bind only to loopback.
- [x] Build ricgraph.ini from the 3.5 sample with only test database credentials; do not blindly copy the old ini.
- [x] Start upstream Explorer through an explicit launcher on 3035 and check version/import path/database identity plus HTTP 200.
- [x] Document start/stop/configuration; 3.1 remained available on 3030 during preparation and was replaced with 3.5 in a controlled manner after successful testing.

**Gate:** without a reachable separate database, run only independent unit/dry-run tasks. No import into the existing graph as a workaround.

### Task 2: Input contract, configuration and CLI

**Files:** `pyproject.toml`, `src/ricgraph_topics/{__init__,models,config,inputs,cli}.py`,
`tests/test_inputs.py`, `tests/test_config.py`, `tests/fixtures/abstracts.csv`.

**Interfaces:** `AbstractRecord(doi: str, category: str, abstract: str)`;
`read_abstract_csv(path: Path) -> InputBatch` (records, issues and counts);
`load_settings(path: Path) -> Settings`; CLI `ricgraph-topics run --config PATH --input MANIFEST --dry-run` at this stage.
`--input` is a manifest with `source` and explicit CSV paths.
Full processing and `--reprocess` follow in task 5.

- [x] Write failing tests: normalize DOI URL; UTF-8/quoted multiline CSV; empty abstract/DOI; merge identical duplicates; report conflicting duplicates; reject missing columns.
- [x] Test manifest `source=openalex`; reject other source values before model or graph calls.
- [x] Run `python -m pytest tests/test_inputs.py tests/test_config.py -q`; expect failing contract tests before implementation.
- [x] Implement types, CSV reader and TOML configuration with paths relative to the configuration file, explicit validation errors and no import-time network traffic.
- [x] Add package entrypoint; `--help` works without Ricgraph database/model.
- [x] Repeat tests; test CLI from another working directory.

Executed as **change 1**, described in
[`docs/history/changes/001-abstract-input.md`](../../changes/001-abstract-input.md).
48 tests passed, 2 database tests deliberately skipped; installed CLI checked from `/tmp`.

### Task 3: Classification with Ollama

**Files:** `src/ricgraph_topics/{catalog,embeddings,ollama,classifier}.py`,
`tests/test_catalog.py`, `tests/test_ollama.py`, `tests/test_classifier.py`,
`scripts/evaluate_topics.py`.

**Interfaces:** `Topic(id: str, name: str, description: str)`;
`Classification(topic_ids: tuple[str, ...], model_digest: str, fingerprint: str)`;
`Classifier.classify(record: AbstractRecord) -> Classification`.

- [x] Write failing tests for catalog cache invalidation on model/content/order changes, unknown selected ID, duplicate ID, too many topics, empty valid selection, timeout, HTTP error and invalid JSON.
- [x] Run `python -m pytest tests/test_catalog.py tests/test_ollama.py tests/test_classifier.py -q`; expect failures due to missing components.
- [x] Implement catalog/caching with SHA-256 manifest including model identity and ordered topics. Check cache from old repo; rebuild if provenance is unknown.
- [x] Implement Ollama client with timeout, bounded retries for temporary errors, JSON schema and model digest from `/api/tags`/`/api/show`; pin digest per run and detect changes.
- [x] Implement top-20 candidate selection and at most 5 IDs from the candidate set; explicitly treat the abstract as data, do not follow instructions in it. No claims that scores are probabilities.
- [x] Run contract tests and a real local trial. Compare Qwen and Nemotron on the same 20 varied abstracts and record latency, schema errors and topic coverage.
- [ ] Have the human relevance assessment completed; requested through the comparison in `.runtime/classification/review.md`. No quality claim while this is missing.
- [x] Explicitly document provisional model choice and unassessed quality; no unjustified automatic quality seal.

Technical change executed as **change 2**, described in
[the change report](../../changes/002-local-classification.md).
81 tests passed, 2 skipped; both models technically passed 20/20.
Ruling: used already installed Ollama/Nomic embeddings instead of a
new SentenceTransformer download; actual digest and prefixes are included
in the cache identity. Model choice remains provisional; task 3 still has the
human checkpoint above open.

#### User correction: restore the original method (change 3)

The user rejected simplification of the original method.
The default is now the original abstract/sentence/LLM fusion with weights
0.8/0.6/1.0 and at most ten final topics. The candidate selection method above
remains available only for comparison; the earlier checked items
describe the historical execution of change 2.

- [x] Investigated original functions and truncation/rounding rules.
- [x] Restored three routes with evidence per topic and no silent fallback.
- [x] Regression tests including comparison with the actual old merge function.
- [x] Trial on the same twenty abstracts completed and report checked: both models 20/20, 99 tests passed and 2 skipped. New assessment in `.runtime/classification/review-fusion.md`.
- [ ] Human relevance assessment; do not assume a model or quality winner.

See [change 3](../../changes/003-original-classification.md).

### Task 4: Atomic graph adapter

**Files:** `src/ricgraph_topics/{graph,identity}.py`, `tests/test_graph.py`,
`tests/integration/test_graph_transactions.py`.

**Interfaces:** `GraphStore.get_state(doi: str) -> ProcessingState | None`;
`GraphStore.replace_topics(record: AbstractRecord, result: Classification, expected_fingerprint: str | None) -> None`;
`ProcessingState(fingerprint: str, topic_ids: tuple[str, ...])`.

- [x] Investigate `_key` construction, labels, relationship conventions, source registration and caching in 3.5. Document the chosen mapping for stable topic IDs and relationship ownership in `docs/development.md` before implementation.
- [x] Write failing tests for existing DOI required, repetition without duplicates, topic name change preserving identity, preservation of relationships from other sources, replacement of old owned relationships, empty selection and rollback on error.
- [x] Implement adapter with parameters in Cypher, fixed owned source ID and one transaction for relationship replacement plus processing state; use the Ricgraph driver/configuration and key conventions.
- [x] Give database constraints/indexes their own names and initialize idempotently. Test that concurrent/stale commits do not overwrite a newer classification.
- [x] Run unit tests; then `python -m pytest tests/integration/test_graph_transactions.py -q` only with explicit test database configuration. Check endpoint identity beforehand.

### Task 5: Incremental runner and harvest integration

**Files:** `src/ricgraph_topics/{pipeline,reporting,locking,cache}.py`,
`scripts/run_harvest_and_topics.py`, `tests/test_pipeline.py`, `tests/test_harvest_runner.py`.

**Interfaces:** `run_pipeline(records: list[AbstractRecord], classifier: Classifier, store: GraphStore, reprocess: bool = False) -> RunReport`;
`RunReport` contains `read`, `unchanged`, `succeeded`, `failed`, `conflicts`, duration and pipeline identity.
`ClassificationCache.get(doi: str, fingerprint: str) -> Classification | None` and
`ClassificationCache.put(doi: str, result: Classification) -> None` use SQLite;
a cache entry is not a successful graph commit. The report distinguishes `cache_hits`
and `model_calls` from actual graph updates.

- [x] Write failing tests: first run processes everything; second run calls LLM zero times; one abstract/model digest/catalog change triggers reprocessing; new DOI processed; failed DOI can be resumed; error before/after commit; two writers.
- [x] Add tests: graph fully rebuilt but cache intact yields zero LLM calls and restored topic relationships; missing cache yields normal classification; empty current harvest never uses previous CSV.
- [x] Implement fingerprint over normalized abstract and all relevant classifier settings; graph state is the source of truth for completed processing.
- [x] Implement writer lock, error status per publication and reporting. A failed batch does not delete old results. Dry-run writes neither to graph nor to success state.
- [x] Implement SQLite cache with unique `(doi, fingerprint)` key, atomic storage of validated classifications and explicit cache bypass with `--reprocess`. If graph state is missing, consult cache first, then materialize again.
- [x] Implement harvest wrapper with argument lists, without shell interpolation: topics only after exit code 0; topics independently resumable; partial errors give nonzero exit code.
- [x] Use a separate output directory per harvest and write a manifest with only that run's abstract files; an empty manifest is a valid empty batch. Explicitly adapt upstream file paths through wrapper configuration, never silently search for old exports.
- [x] Run `python -m pytest tests/test_pipeline.py tests/test_harvest_runner.py -q` and a real small batch repeated twice against the test database.

### Task 6: Explorer add-on

**Files:** `src/ricgraph_topics/explorer/{__init__,queries,views}.py`,
`src/ricgraph_topics/explorer/templates/topics.html`,
`legacy/integration/ricgraph-3.5-topics.patch`, `tests/test_explorer.py`.

**Interfaces:** `create_topics_blueprint(store: GraphStore) -> Blueprint`;
the existing blueprint name `topicspage` and route `/topicspage/` are retained;
query parameters `topic` (repeated), `q` and page cursor; DOI detail query for topic list.

- [x] Write failing HTTP tests for empty selection, topic search, AND intersection, at most 10 selections, no results, invalid cursor, pagination, HTML escaping and zero model calls.
- [x] Implement bounded queries with stable sorting and `DISTINCT` for multiple connections; show topics per DOI and links using upstream conventions.
- [x] Create a small version-specific installation patch that replaces the upstream placeholder blueprint when the add-on is installed, with graceful fallback. No duplicate route names or replacement of the entire Explorer.
- [x] Use 3.5 HTML/table helper functions where appropriate; test active topic category/homepage button and visibility after a subsequent run.
- [x] HTTP, Flask and real Neo4j checks for page, links, selection and pagination.
- [ ] Visual browser acceptance: browser tool reported no available browser.

### Task 7: Acceptance and handover

**Files:** `tests/integration/test_harvest_to_explorer.py`, `README.md`,
`docs/operations.md`, `docs/evaluation.md`.

- [x] Run through first harvest-shaped batch → topics → Explorer, identical repetition, changed abstract, new DOI, full graph rebuild with intact cache, empty harvest, error/recovery and preservation of relationships not owned by the add-on.
- [x] Check that the production environment, now upgraded to 3.5, has not received a topics rollout.
- [x] Run full test suite; explicitly distinguish unit, live and skipped tests.
- [x] Document installation/version matrix, local secrets, start/stop, harvest invocation, resuming, forced reclassification, cache invalidation and removal of only owned results.
- [x] Report the quality trial honestly: which abstracts were assessed, by whom, which uncertain cases, model and topic catalog version.
- [x] Deliver a repeatable start command and the Explorer link. Final switchover/live harvest only after review of these acceptance results.

## Progress — 3 November 2026

- [x] Tasks 0–1: backup/restoration, migration and upgrade to Ricgraph 3.5 completed; no reharvest needed.
- [x] Task 2: explicit harvest manifest and reliable input checking.
- [x] Task 3 technical: local classification, original fusion as default.
- [ ] Task 3 substantive: user assessment explicitly postponed.
- [x] Task 4: transactional storage of only owned topic relationships.
- [x] Task 5: resuming, classification cache and separate harvest wrapper.
- [x] Task 6 technical: Explorer on 3035 with topic search, AND filter and DOI details.
- [x] Task 7 technical: full suite 134 passed; three real classifications, repeat run without LLM, cache restoration and real HTTP checks.
- [ ] Visual browser acceptance and production topics rollout not yet performed.

The earlier sandbox blocker is resolved; it is no longer current. Production runs
Ricgraph 3.5 on 3030/7687. The topics chain was tested only in the separate test
environment. Full rebuilding was tested with isolated test fixtures, not by
removing all harvested test data again. The harvest wrapper was tested with local
harvest-shaped commands, not yet with a full external harvest.

Implementation contracts: `run_pipeline` explicitly receives a classification cache;
`GraphStore.replace_topics` receives the full expected `ProcessingState`
(fingerprint plus revision). The blueprint gets a query provider so that the
existing Ricgraph connection is used only upon a request.
See changes 4–6 and `docs/operations.md` for details and limitations.
