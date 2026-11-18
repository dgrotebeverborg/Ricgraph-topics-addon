# Topics: create a file first, then import

This is the new workflow after a Pure/OpenAlex harvest. The standalone Python package
first creates JSON and Markdown. Classification does not open a Ricgraph database.
Import reads only the JSON file and does not call a model.

## 1. Choose input

Create an input manifest, for example `input.json`:

```json
{
  "schema": "ricgraph-topics-input/v1",
  "sources": [
    {"source": "pure", "files": ["abstracts.csv"], "metadata_files": ["metadata.csv"]}
  ]
}
```

Paths are relative to the manifest. `source` is `pure` or `openalex`.
Abstract CSVs have `NAME,VALUE,CATEGORY,ABSTRACT`; metadata CSVs have
`NAME,VALUE,CATEGORY,TITLE` and optionally `VENUE,URL_MAIN`.
Use CSV files from the harvest or create a selection in this format.
The script does not start a harvest itself or look up abstracts on the internet.
Pure HTML is converted to readable text; the model input text is included in the result.

Identities are `DOI`, `PURE_ID_RESOUT` (including datasets/software) or
`PURE_ID_PRESS_MEDIA`. Pure IDs must be UUIDs. People and organizations
are not classified. At import, the identity and category must match an existing
Ricgraph node exactly; no new research items are created.
Source priority for the same identity: Pure abstract, OpenAlex abstract,
Pure with title only, OpenAlex with title only. Conflicting duplicate source records
are rejected. A title without an abstract can be classified but provides less context.

## 2. Classify into files

After installing the package (`python -m pip install -e '.[openalex]'`):

```bash
python -m ricgraph_topics.cli classify \
  --input input.json \
  --model-dir /path/to/topic-classifier-v2 \
  --model-manifest /path/to/models/MANIFEST.json \
  --taxonomy /path/to/data/topics/topics.json \
  --threshold 0.10 --max-topics 4 \
  --output results/run-001.json
```

This uses the locally stored OpenAlex v2 topic classifier. Weights and taxonomy
are checked against their hashes. The files must already be present;
this command does not download them. CUDA is used by default; `--device cpu` is available.
The current local model environment is shown below. This classifier does not use Ollama.

This creates `run-001.json` and `run-001.md` (or a custom Markdown path via `--review`).
Existing output is rejected: choose a new name for each run. Every classification
run recomputes results; this new workflow does not yet have a cache to skip unchanged input.
Progress goes to stderr; the final report goes to stdout as JSON.

The model receives the title, abstract (at most 4,000 characters) and venue, followed
by token truncation at 384 tokens. The result stores at most four topic candidates and
truncation information. These are alternatives for the primary topic, not
independently confirmed secondary topics. By default, candidates with a score
**strictly greater than 0.10** are selected, with at most four topics. Exactly 0.10
is excluded. The selection is not padded to four, and there is no fallback to the
primary topic if no score exceeds the threshold. `--threshold` accepts a finite number
between 0 and 1; `--max-topics` accepts an integer from 1 to 4. The rule is saved in
the JSON provenance. This is a practical selection rule, not a guarantee of content quality.
A model result of `not_classifiable` retains no candidates or selection.

Older result files with at most three candidates and only the primary topic
selected remain readable and importable; import does not apply a new selection rule.
Note: an empty selection with `include` removes existing add-on topics during import.
Use `skip` to preserve those assignments.

## 3. Optionally review

Read the Markdown file: each item shows its identity, source link if supplied,
title, abstract and candidates with scores. Optionally copy the JSON for review.
Only these fields may be edited in each record:

```json
"decision": "include",
"selected_topic_ids": ["https://openalex.org/T11653"]
```

- `include`: import the selected candidates.
- `skip`: leave this item in Ricgraph completely untouched.
- Selections must come from this item's candidates; an empty selection removes
  existing topic assignments made by this add-on for this item.
- `not_classifiable` has no candidates. With `include`, existing add-on assignments
  are therefore removed; use `skip` to preserve them.

Review is optional. Changes to Markdown have no effect on import.
The remaining JSON content is protected against accidental changes by an integrity
hash; this is not a digital signature. Keep model and input data unchanged.

## 4. Check the import first, then execute it

```bash
python -m ricgraph_topics.cli import \
  --input results/run-001.json --ricgraph-ini /path/to/ricgraph.ini --dry-run

python -m ricgraph_topics.cli import \
  --input results/run-001.json --ricgraph-ini /path/to/ricgraph.ini
```

`--dry-run` reads the database and reports, among other things, `would_write`, `skipped`
and `failed`; it writes nothing. Without this option, each item is written transactionally.
The entire file is validated beforehand; database errors per item can still result in
a partial import (`partial_failure`, exit code 1). Check the report accordingly.
Repeating exactly the same successful import changes nothing. An older export
must not undo a newer import. Existing Pure assignments are protected against
replacement by OpenAlex input. Only this add-on's relationships are replaced.

The existing Topics page in the Explorer can display these assignments, including
items with a Pure ID without a DOI. The Explorer must have been started with the
add-on integration; restart an already running Explorer after a code update. For
integration configuration, see [operations.md](operations.md). The existing `run`
command is the legacy workflow: it classifies and writes directly, without this file step.

## On this computer: tested commands

Run these from the root directory `ricgraph-topics-HUgrad-winter2025-2026`.
The trial input contains 25 items from the earlier selection; for a different
selection, create a new input manifest with the corresponding CSV files.

```bash
PYTHONPATH=src .runtime/multitype-20261111/model-runtime/bin/python -m ricgraph_topics.cli classify \
  --input .runtime/file-workflow-20261112/input.json \
  --model-dir .runtime/multitype-20261111/openalex-classifier/weights/topic-classifier-v2 \
  --model-manifest .runtime/multitype-20261111/openalex-classifier/v2/models/MANIFEST.json \
  --taxonomy .runtime/multitype-20261111/openalex-classifier/v2/data/topics/topics.json \
  --output .runtime/file-workflow-20261112/results-next.json

PYTHONPATH=src .runtime/addon-venv/bin/python -m ricgraph_topics.cli import \
  --input .runtime/file-workflow-20261112/results-reviewed.json \
  --ricgraph-ini /home/david/ricgraph_venv/ricgraph.ini --dry-run
```

The completed trial is in `.runtime/file-workflow-20261112/results.md` and
`results.json`. In `results-reviewed.json`, only one item with a mismatched
Ricgraph category was set to `skip`. This is not content approval of the topics.
The checked import trial reports 24 possible writes, 1 skip, 0 errors and 0 writes.
For the actual import, use the same command without `--dry-run`.
