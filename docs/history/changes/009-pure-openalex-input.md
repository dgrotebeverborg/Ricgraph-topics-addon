# Change 9 — Pure and OpenAlex as abstract sources

## What changes

The standalone topics program now accepts abstract CSVs from both Pure and
OpenAlex. Existing OpenAlex manifests remain valid. A combined manifest lists
both sources and their explicit files:

```json
{
  "conflicts": "skip",
  "sources": [
    {"source": "pure", "files": ["pure/pure_resout_abstracts-2026-UU.csv"]},
    {"source": "openalex", "files": ["openalex/openalex_abstracts-2026-UU.csv"]}
  ]
}
```

For the same DOI, a usable Pure abstract takes priority. If it is missing, OpenAlex
is used. Source order in the manifest does not affect this choice. Pure HTML is
converted to text, including HTML entities and paragraph boundaries. Topics remain
standardized OpenAlex topics, even when the abstract comes from Pure.

Files are not automatically searched for outside the specified list. An empty
source list remains an empty input source. A failed harvest is not a valid empty
harvest: use the combined list only after both harvests have been checked.

## Duplicate and conflicting DOIs

Identical records within a source are merged. Different abstracts or categories
for the same DOI within one source produce an error by default, as before.
With explicit `"conflicts": "skip"`, all records for that DOI are excluded from
**both** sources and reported. A conflicting Pure DOI therefore does not fall back
arbitrarily to OpenAlex. This does not delete old results in the graph.

The real Pure export for 2026 contained such a conflict for
`10.1093/jncimonographs/lgag003`. The prepared run manifest therefore uses the
explicit skip option. Raw harvest files are preserved.

The current add-on links by DOI. Pure records with only `PURE_ID_RESOUT` are
reported with `unsupported_name`. No invented DOIs or new publication nodes are created.

## Repeat runs and provenance

`AbstractRecord.source` is included in the fingerprint. Graph status now contains
`_rt_abstract_source`, in the same transaction as topic relationships and other
processing status. Consequently, the first processing with this version invalidates
the older fingerprints that lack a source once.

An OpenAlex-only run does not overwrite an earlier Pure result, even with
`--reprocess`. This is counted separately as `source_protected`. Restoring missing
Pure relationships requires Pure or combined input. The graph adapter also checks
this priority transactionally against concurrent writers.

## Files

- `models.py`: abstract source, input paths, excluded DOIs and counts.
- `inputs.py`: manifest validation, Pure text normalization, source selection and conflict policy.
- `cli.py`: also protects all files in combined manifests against overlapping
  cache paths; reports source distribution, conflicts and displaced records.
- `pipeline.py` and `graph.py`: log/store the source and preserve Pure results.
- `harvest.py` and `scripts/run_harvest_and_topics.py`: optional `--source pure`;
  matching default pattern and source in the manifest. This is the single-source
  convenience wrapper; use the combined manifest for both sources together.
- Tests for both orders, HTML, missing abstracts, within-source conflicts,
  cross-source exclusion, manifest validation, path protection, wrapper and graph status.

## Verification

New behavior cases were first tested to fail and then implemented.
154 tests pass, including database integration tests. Even a batch containing only
conflicts lists the excluded DOIs in the final report; this was added after review.
The real Pure CSV was validated with the CLI, so input has not been tested only
against synthetic fixtures. An independent reviewer confirmed the need for the
conflict policy and found no other major problems in source priority, fingerprints,
input path protection or transactional source checks.

Operational harvest results and the final test outcome are in
[harvest-2026.md](../../harvest-2026.md). The classification method and Explorer
formatting were not changed in this update.
