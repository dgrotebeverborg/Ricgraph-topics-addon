# 013 — A result file first, then import

## Background and result

The direct pipeline offered no separate handoff step to inspect topics first.
The new Python commands `classify` and `import` split this up. Classification
creates JSON plus readable Markdown without a database connection. Import uses
the saved selection without classifying again. The [user guide](../../file-workflow.md)
describes all steps and local commands.

## Changes by component

1. **Local classifier** — `openalex_classifier.py` loads the verified OpenAlex v2
   weights and taxonomy, with recorded preprocessing and hashes. Title, abstract
   and venue form the input. Up to three candidates are retained; by default,
   only the primary topic is selected. The optional dependency group `openalex`
   contains model libraries; import does not need them.
2. **Harvest input** — `transfer_inputs.py` reads an explicit new manifest and
   joins abstract and metadata CSVs by identity. Title-only records are retained.
   Pure abstracts take priority over OpenAlex abstracts, followed by title-only
   input. Identical author duplicates are merged; conflicts are rejected.
3. **Result and review** — `artifacts.py` stores input, candidates, scores, model
   provenance, truncation and selection. Export writes atomically per file and
   overwrites nothing. Only `decision` and `selected_topic_ids` may change.
   All other content is checked with an integrity hash.
4. **Separate import** — `transfer.py` first validates the entire file, then
   existing targets. Dry-run writes nothing; repeating the same import is
   idempotent. Skip leaves earlier topics intact; include with an empty selection
   removes only the add-on's own topic relationships. Per-item errors produce a
   partially failed report and exit code 1; the batch is not a single shared transaction.
5. **Graph and Explorer** — `identity.py`, `graph.py` and `explorer/` support DOI,
   PURE_ID_RESOUT and PURE_ID_PRESS_MEDIA. Category and full identifier are checked.
   The extra identifier check prevents confusion for Ricgraph keys where `|` has
   been converted to `_`. Import stores the artifact date and hash and rejects
   older exports after a newer import. Explorer also displays items without DOIs
   and preserves existing DOI links and styling.
6. **CLI and documentation** — `cli.py` offers two separate commands alongside the
   existing `run`. README links to the new guide. `run` explicitly remains the
   legacy route that writes directly to the graph.

## Verification on 12 November 2026

- Full test suite with `RICGRAPH_TEST_MIGRATION_DB=1`: **200 passed**, including
  real graph/import/Explorer tests on the separate Neo4j port 7695.
- `ruff check src/ricgraph_topics tests`: passed.
- Actual GPU classification of 25 trial items to JSON and Markdown: passed.
- Production dry run on the original result found one category mismatch for DOI
  `10.1001/jamanetworkopen.2026.23340`. In a check copy, only this item was set to
  skip; no category was changed to bypass validation.
- Repeated production dry run with that copy: 25 read, 24 possible writes,
  1 skip, 0 errors, **0 writes**. No production topic writes performed.
- The regression test for the colliding Ricgraph key failed before the fix and
  passes afterwards, for both import validation and Explorer lookup.
- Tests explicitly check that classification does not open a graph, import does
  not call a model, review cannot introduce unknown candidates and reimporting
  produces no additional changes.

Local trial files are in `.runtime/file-workflow-20261112/`: `results.json`,
`results.md`, `results-reviewed.json` and `import-reviewed-final-dry-run.json`.
These runtime files are not tracked in Git. The review copy contains a technical
skip, not substantive approval of topics.

## Limitations

Each new classify command recomputes results; automatic selection of only changed
input has not yet been implemented for this route. Choose a new filename for each
export. The classifier was tested with local model files; model download is not
part of this command. Substantive quality per item type still needs assessment,
especially with little text. Explorer integration was tested through Flask against
the test database; a running server must be restarted after the code update.
No production Explorer was deployed as part of this work.
