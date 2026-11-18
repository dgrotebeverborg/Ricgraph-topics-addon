# Change 5 — resumable processing after a harvest

## Change and reason

The CLI now processes an explicit OpenAlex manifest into existing DOI nodes in
Ricgraph. `--dry-run` continues to validate input only. An empty current batch
processes nothing, even when older exports are present on disk.

- `pipeline.py` compares abstract and pipeline fingerprints with graph status.
  Unchanged, completely stored results are skipped. Changed input, models,
  catalog or classifier settings are reprocessed.
- `cache.py` stores classifications in SQLite, separate from Ricgraph. After a
  graph rebuild or missing relationships, results can be restored without new
  classification. A cache entry does not prove a successful graph commit.
- `locking.py` prevents two concurrent writers using the same cache on Linux.
  The graph adapter also checks revisions on every transaction.
- `runtime.py`, `config.py` and `cli.py` connect configuration, Ollama, cache and
  graph. Errors are reported per DOI; earlier successful DOIs remain stored.
  `--reprocess` bypasses both skipping and the classification cache.
- `embeddings.py` loads vectors only when classification is needed. A fully
  unchanged run therefore does not rebuild a missing embedding cache either.
- Configuration rejects overlapping input, output and lock paths, including
  symlinks and existing hardlinks. The Git ignore for private configuration is
  restricted to `/config.py`, so the package module `src/ricgraph_topics/config.py` is included.
- `harvest.py` and `scripts/run_harvest_and_topics.py` run each harvest in a new
  directory. Only exit code 0 triggers topic processing of the CSVs from that
  directory. Commands use argument lists; the wrapper does not interpret shell code.

Reports separately include `unchanged`, `succeeded`, `failed`, `conflicts`,
`cache_hits`, `classification_calls` and `model_calls`. The last counter counts
logical LLM chat calls, not embedding calls, metadata requests or retries.
Model metadata is still requested to determine the current fingerprints.

## Verification

Unit and integration tests cover repetition, changed input, new DOIs, cache
restoration, errors before/after graph commit, the writer lock and forced processing.
Path checks and deferred embedding construction were checked with regression tests
after review. A complete rebuild was tested with a small isolated graph fixture;
the full harvested test database was not erased for this purpose.

A real local Qwen run with three existing test publications gave:

| Run | Graph updates | Skipped | Cache restorations | LLM calls |
|---|---:|---:|---:|---:|
| First processing | 3 | 0 | 0 | 3 |
| Identical repeat | 0 | 3 | 0 | 0 |
| Restoration after removing the add-on's own relationships for one DOI | 1 | 2 | 1 | 0 |

Even without an existing embedding cache file, the repeat run remained at zero
LLM calls and no embedding cache was created. The wrapper was tested with a local
harvest-like command producing CSVs, and with an empty subsequent run. This step
did not perform a complete external harvest or topic run on the production database.
Private evidence files are in `.runtime/functional-demo/`.
