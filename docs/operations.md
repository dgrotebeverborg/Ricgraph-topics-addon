# Using Ricgraph Topics

## Status and installation

The add-on works with Python 3.11+, Ollama, Neo4j and Ricgraph 3.5. The writer lock
uses Linux `fcntl`. The Explorer hook explicitly supports Ricgraph 3.5.
Technical acceptance testing runs on test Neo4j 7695 and test Explorer 3035.
Production uses Neo4j 7687 and Explorer 3030 and has not received the topics rollout.

From this repository:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
```

Use your own TOML file, such as `examples/topics.toml`. Paths in it are relative
to the TOML file. Explicitly specify the intended Ricgraph ini, OpenAlex topic catalog,
SQLite cache and embedding cache. The catalog and models must be available locally;
runtime files and credentials are not included. Qwen is the configured model for now;
a comparison of content quality is still pending. Use the actual local Ollama model
names. Catalog content, model digests and classifier settings help determine whether
existing classifications remain valid.

## Batches and resuming

A manifest contains only the files from the current harvest. A single source
can be `openalex` or `pure`:

```json
{"source": "openalex", "files": ["openalex_abstracts.csv"]}
```

For a combined Pure/OpenAlex run, use the manifest format from
[change 9](changes/009-pure-openalex-input.md). Pure takes precedence; OpenAlex supplements
missing usable Pure abstracts. `conflicts: "skip"` excludes ambiguous DOIs from
both sources; without this option, input validation stops on a conflict within a source.
Reuse the combined input for subsequent runs so that both sources remain available.
The first run with source provenance reprocesses old fingerprints without a source
once. `source_protected` means that an OpenAlex-only run preserves an existing Pure
result; repairing that result requires Pure input.

CSV paths are relative to the manifest; `files: []` is a valid empty batch.
See change 1 for CSV columns and normalization. Old exports are not searched.
DOIs must already exist in Ricgraph.

```bash
.venv/bin/ricgraph-topics run --config /absolute/topics.toml --input /absolute/manifest.json --dry-run
.venv/bin/ricgraph-topics run --config /absolute/topics.toml --input /absolute/manifest.json
```

Repeat the same command after an interruption. Graph state determines what is complete;
SQLite can reuse classifications when graph results are missing. Back up that cache
if recomputation is expensive. Do not delete or copy an active cache during a run.
`--reprocess` forces a new classification, even with the same fingerprint. A change
to the model, catalog or relevant settings automatically invalidates results.
The default method is `original-fusion`.

JSON statuses `complete`/`empty_batch` give exit code 0; `partial_failure` gives 1.
Input/configuration errors produce an error message and a nonzero exit code.
`model_calls` counts LLM chat calls, not metadata or embedding requests. SQLite
contains classifications and evidence, not full abstracts; still handle exports
and logs according to the usual local access rules.

## After a harvest

```bash
.venv/bin/python scripts/run_harvest_and_topics.py \
  --config /absolute/topics.toml \
  --output-root /absolute/harvest-runs \
  --abstract-glob 'openalex_abstracts*.csv' \
  -- /absolute/ricgraph-venv/bin/python /absolute/harvest_openalex_to_ricgraph.py
```

For a single Pure harvest, add `--source pure`; omit `--abstract-glob` to use
the default Pure pattern. The wrapper runs one source. For a paired harvest,
use the combined manifest after both harvests have finished.

Add your own harvest arguments. The wrapper creates a fresh working directory;
the harvester must write its abstract CSVs there. Use absolute script and
configuration paths for the harvest command. Adjust the output pattern explicitly
if needed. A command that only writes files elsewhere produces an empty batch here.
Do not use shell operators in the argument list.

Each run saves `harvest.log`, `topics.log`, `manifest.json` and `run-report.json`.
If the harvest fails, topics are not started. If the harvest succeeds but the
topics run fails, the topics CLI alone can be repeated with that run's manifest.
The wrapper has been tested with local commands that mimic a harvest. The separate
local 2026 harvest and validation with real Pure abstracts are documented in
[harvest-2026.md](harvest-2026.md); OpenAlex cursor pagination requires a valid API key.

## Explorer

Install this package in the Python environment of the intended Explorer as well,
then explicitly modify its checkout:

```bash
/absolute/explorer-venv/bin/python -m pip install -e /absolute/ricgraph-topics-HUgrad-winter2025-2026
.venv/bin/python scripts/install_explorer_addon.py --ricgraph-root /absolute/ricgraph-3.5
```

Then restart that Explorer with its normal startup command. This workspace
has a local test launcher; from the repository:

```bash
.runtime/venv35/bin/python -u .runtime/start_explorer35.py
```

Do not start a second process if 3035 is already in use. Stop your own foreground
process with Ctrl-C, or stop only the identified test process before restarting.
The current page is <http://127.0.0.1:3035/topicspage/>. The launcher and ini are
local runtime configuration, not a general Ricgraph distribution.

To roll back the hook: stop that Explorer, compare the current source code with
`ricgraph_explorer.py.before-topics-addon`, restore that backup if doing so will
not lose later changes, and restart. The graph data are preserved.

## Add-on data and maintenance

The owner of add-on relationships is `_rt_owner=ricgraph-topics-addon/v1`. During
an explicitly chosen cleanup, remove only relationships with exactly that property,
in both directions, and their associated add-on `_rt_*` processing state. Never
remove DOI nodes, shared topic nodes or all `LINKS_TO` relationships. Add-on topic
labels, metadata and constraints may be shared by remaining add-on results;
inspect them first. Back up the database beforehand. A subsequent run can rebuild
add-on relationships from the cache. The normal runner does not clean up shared nodes.

## Tests

```bash
.runtime/addon-venv/bin/python -m pytest -q
RICGRAPH_TEST_MIGRATION_DB=1 .runtime/addon-venv/bin/python -m pytest -q
```

The second command requires the prepared local test database and backup manifests.
Integration tests check the test port and database identity and clean up their own
fixtures. Do not run integration tests in parallel: some synthetic topic IDs are
shared. Verification on 3 November 2026: 134 tests passed, including live integration;
without opt-in: 123 passed, 11 skipped. The built wheel contains the configuration
module and Explorer template. This does not constitute a content review of the topics.
