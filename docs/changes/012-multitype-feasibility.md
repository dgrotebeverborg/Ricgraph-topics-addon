# Change 12 — plan and feasibility trial for multiple item types

On 11 November 2026, the user requested a plan followed by tests for topics on
Pure publications, datasets, software and media items, with permission to harvest
Ricgraph. The [design](../superpowers/specs/2026-11-11-multitype-topics-design.md)
and [execution plan](../superpowers/plans/2026-11-11-multitype-topics.md) separate
the feasibility trial from the later product extension.

## What was done?

- Investigated upstream OpenAlex v2 and pinned it to commit
  `98df3b96c36128819075dd86949c9f18411fab40`.
- Reproduced the published benchmark from saved predictions. This checks the
  upstream evaluation script, not our local classification quality.
- Performed a Pure harvest on the existing local Ricgraph with
  `--empty_ricgraph no --organization UU --year_first 2026 --year_last 2026`.
  Only datasets and press/media were enabled; exit code 0. The parser's normal
  author links were updated; no separate directory harvest was performed.
- The configured limit of 200 turns out not to be a hard limit: upstream retrieves
  full pages of 500. Actual downloads: 245 datasets and 500 media records. Dataset
  import then filters for 2026. This pagination was not changed in product code.
- Combined the existing 2026 research-output export with the new input.
  Deterministic selection: 10 publications, 4 unique datasets, 1 software item,
  10 media items. The software item has only a title, no abstract.
- Selection is restricted to items with descriptions, except for the explicit
  software title trial. Of the 413 supported media items, 381 have no description
  and were therefore not included. The research-output export also excluded 290
  journal articles and one dataset without descriptions. This selection therefore
  supports no quality claim about all harvested items.
- All 25 name/value identities exist uniquely in Ricgraph. Categories also match
  for 24. DOI `10.1001/jamanetworkopen.2026.23340` is a journal article in Pure and
  a review in the graph. No automatic correction was made.
- Existing add-on suite: **142 passed, 12 skipped**. Skipped tests are opt-in/
  integration checks; this is not full live Explorer acceptance.
- Checked CUDA with a small random Qwen3 architecture. This proves that the runtime
  can execute the model type, not that the full weights fit.

## Local model trial

The real model trial was started as a separate process and was still downloading
the 15.227 GB of model files when this report was written. Current state is in
`.runtime/multitype-20261111/probe-status.json`; the log is in `probe.log`.
Loading occurs only after every file matches the SHA256 from the upstream
manifest. Downloading supports resumption and limited retries.

After verification, the runner automatically performs:

1. Load the original bf16 model, batch size 1, on the 24-GB NVIDIA GPU.
2. Classify the 25 trial items, recording time and truncation per record.
3. Repeat three records and compare exact outcomes.
4. Two negative controls: empty text and only `data.csv` as a title.
5. Classify the previous one hundred publications and compare the primary topic
   with the saved OpenAlex assignments. This is agreement, not accuracy.
6. Update `review.md`, `summary.json` and status; errors remain visible.

The runner does not write topics to Ricgraph or send source texts to an external
classification service. Only weights/dependencies are downloaded. A dedicated
runtime venv uses PyTorch 2.11.0+cu130 read-only from the existing installation,
with locally pinned Transformers 4.57.6. The add-on environment and global packages
were not changed. The initially started full separate dependency download was
stopped to reuse the existing working CUDA stack.

View progress from the repository:

```bash
cat .runtime/multitype-20261111/probe-status.json
tail -f .runtime/multitype-20261111/probe.log
```

Resume after stopping or failure, provided the previous process is no longer running:

```bash
.runtime/multitype-20261111/model-runtime/bin/python -u \
  .runtime/multitype-20261111/run_probe.py
```

## What can we not yet conclude?

The substantive quality of the new local classifier has not yet been assessed.
A software title without a description is not a usable basis for establishing
quality for software in general. Some media descriptions contain only a URL,
and some dataset descriptions still contain encoded HTML. The trial preserves
these limitations and invents no additional information.

The OpenAlex classifier reads up to 4,000 abstract characters and 384 tokens of
the combined input. Truncation is reported. Its second/third topics are alternative
primary topics with a softmax score; they have not been independently validated
as relevant secondary subjects.

The current product add-on and Explorer are still DOI-based. Support for Pure
IDs, generic records and the new classifier is described in phase 5 of the plan
and has not yet been implemented. Technical model execution, substantive assessment
and working end-to-end integration remain separate criteria.

## Sources and local evidence

- [Upstream v2](https://github.com/ourresearch/openalex-topic-classification/tree/98df3b96c36128819075dd86949c9f18411fab40/v2)
- [Model input and reproducibility](https://github.com/ourresearch/openalex-topic-classification/blob/98df3b96c36128819075dd86949c9f18411fab40/v2/REPRODUCE.md)
- Private run directory: `.runtime/multitype-20261111/`, including `selection.json`,
  `provenance.json`, `harvest/receipt.json`, `addon-tests.log`, `process.json`,
  `prepare.py`, `run_probe.py`, raw harvest files and derived input.

A separate review checked the trial scripts. In response, excluded items were
explicitly counted and predictions now receive a run ID. A targeted check confirms
that a restart does not display old predictions as new results and that an error
also updates summary status while retaining earlier technical checks. This check
is stored locally in `check_reporting.py`.

Code MIT; model weights Apache-2.0 according to upstream. The release catalog is
used for class order; our older local catalog does not determine it.
