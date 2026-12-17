# Local harvest for 2026 — UU

Executed on 4 November 2026 at the user's explicit request.
Target database: existing local Ricgraph 3.5, Neo4j on 7687.
Both commands use `--empty_ricgraph no --organization UU
--year_first 2026 --year_last 2026`. The database is supplemented, not emptied.

## Output and reproducibility

All files are stored privately under `.runtime/harvest-2026/`, with separate `pure/`
and `openalex/` directories, and `harvest.log` and `receipt.json` for each source.
Scripts are derived from the installed Ricgraph 3.5 harvesters. SHA256 hashes of
the original and execution copy are in `script-provenance.json`. The installed
harvesters and ini were not modified.

Pure is limited to research outputs for 2026. The endpoints for the full
people/organization directory, datasets and press/media were disabled for this
topics-focused run in the local execution copy. The normal author links created
by the research output parser are still updated. No projects were harvested.
Pure READ API access was checked beforehand (HTTP200).

The first OpenAlex attempt failed with HTTP401 during cursor pagination without
an API key. After the user supplied the key, page 1 and page 2 were checked again
(both HTTP200). All 8,785 OpenAlex records were then retrieved.
The database import completed with exit code 0; the earlier failure receipt is
retained as `openalex/receipt-before-key.json`. The API key is removed from new
log lines before they are written to `openalex/harvest.log`.

## Final status after adding the API key

Pure retrieved 6,684 records. The abstract export contains 5,018 rows:
4,774 DOI rows and 244 Pure ID rows. After validation, the add-on accepts 4,765
unique DOI abstracts: 251 skipped rows, two identical duplicates and one
conflicting DOI (two rows), `10.1093/jncimonographs/lgag003`.
The 251 skipped rows consist of 244 Pure ID records without a DOI, four empty
abstracts after HTML normalization, two conflicting rows and one invalid DOI.
The full Pure research output import completed with exit code 0, including
the normal author/organization links created by this parser. OpenAlex was also
fully imported: exit code 0 at 11:25 on 4 November 2026. The final check reports
`ready_for_topics`: all 9,131 selected DOIs exist exactly once in the database;
there are no missing or ambiguous targets. The cache/source checks after the
harvest pass with zero LLM calls.

## Combined abstract input

The Pure export contains 5,018 rows and OpenAlex 7,186: 12,204 input rows in total.
After source selection and validation, **9,131 unique publications** remain:

- 4,761 use Pure.
- 4,370 use OpenAlex as a supplement.
- 2,807 lower-priority records are superseded by Pure.
- Two identical duplicates are merged.
- 264 rows are skipped: 244 without a DOI identity, four empty abstracts,
  one invalid DOI and fifteen rows across five conflicting DOIs.

Conflicting DOIs are excluded from all sources, even if the conflict occurs
only in OpenAlex: `10.1016/j.jcrc.2026.155558`, `10.1029/2026gl122545`,
`10.1063/5.0328844`, `10.1093/jncimonographs/lgag003` and
`10.1109/lsp.2026.3706072`. As a result, the Pure selection in the combined batch
is four smaller than in the Pure-only validation. All details are in the private
`combined-input-validation.json`; CSV checksums are in `abstract-file-checksums.json`.

## Software verification

154 tests passed, including the opt-in tests against the separate test database on 7695.
New tests cover source priority, HTML normalization, conflicts, combined
input path protection, source-preserving processing and transactional provenance.
See [change 9](history/changes/009-pure-openalex-input.md).

The combined manifest was successfully validated with `--dry-run`. No full
classification of thousands of publications was started; the real-world check
below is limited to a few publications.

## Real-world check of the topics program

Two genuinely harvested Pure abstracts were classified with the local model
and stored in the regular local database (both succeeded, no errors). An identical
repeat skipped both with zero LLM calls. The stored source is `pure` and all
add-on topic relationships are present. All 4,765 accepted Pure DOIs have exactly
one corresponding publication node in the local graph.

A second real-world check used actual input from both harvests: a Pure abstract
with an OpenAlex counterpart and one OpenAlex supplement. Pure took precedence
in the overlap; the OpenAlex supplement received nine topics. Repeating the run
reported two unchanged publications and zero LLM calls. A subsequent OpenAlex-only
check reported `source_protected=1`, `unchanged=1` and zero LLM calls. Both stored
sources and topic relationships were verified directly in the graph.

The combined input is in `.runtime/harvest-2026/manifest.json` and the configuration
points to the regular local database. Both imports and the final check are complete;
this input is ready for a topics run.

Startup command for the combined input, from the repository:

```bash
.runtime/addon-venv/bin/python -u -m ricgraph_topics.cli run \
  --config .runtime/harvest-2026/settings.toml \
  --input .runtime/harvest-2026/manifest.json \
  > .runtime/harvest-2026/topics-report.json \
  2> .runtime/harvest-2026/topics-progress.log
```

For only the completed Pure input, the manifest can be replaced with
`.runtime/harvest-2026/pure/manifest.json`. The two validated DOIs are skipped
when using the same cache. The topics Explorer on 3035 still uses the test
database; this has not deployed the Explorer hook to the regular 3030 instance.

## Automatic final check

After the OpenAlex import,
`.runtime/harvest-2026/verify_after_harvest.py` automatically checked all 9,131 DOI
targets, source provenance, existing topic relationships and cache reuse without
new model calls. The current status is in
`.runtime/harvest-2026/completion.json`:

- `waiting_for_harvest`: import is still running.
- `checking_database`: import succeeded, checks are running.
- `ready_for_topics`: imports and checks succeeded.
- `needs_target_review`: missing or ambiguous DOI targets need review.
- `verification_failed`: check failed; details are in the report/log.

The final check completed on 4 November 2026 at 11:25 with `ready_for_topics`.
It did not start a full topics classification. The new assessment run of 100
articles mentioned below is a separate evaluation.
