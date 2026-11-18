# Change 2 — local topic classification with Ollama

Date: 3 November 2026. Part of task 3 of the implementation plan.
Status: technical implementation and local comparison completed;
human relevance assessment and final model choice remain open.

## What changes and why?

After change 1, we could only read and validate abstracts. The add-on can now find
candidate topics for each validated abstract and have a local model choose from
them. The original prototypes remain available; the new core does not depend on
the old external Willma service.

This change does not write topics to Ricgraph. The existing `run --dry-run`
continues to validate input only. For now, classification runs through a separate
evaluation command, until the graph adapter and resumable runner are ready.
The running Explorer has not been modified.

## Changed files

| File | Change and reason |
|---|---|
| `src/ricgraph_topics/catalog.py` | Reads the OpenAlex JSONL catalog; rejects empty catalogs, invalid IDs and duplicate topic IDs. Defines `Topic` and deterministic SHA-256 fingerprints. |
| `src/ricgraph_topics/embeddings.py` | Builds an embedding index and finds the 20 nearest candidates using cosine similarity. Validates counts, dimensions, finite values and nonzero vectors. |
| `src/ricgraph_topics/ollama.py` | Local HTTP client with timeouts, bounded retries, JSON schema, model digest checks and controlled errors. Cloud-backed models, proxies and redirects are rejected. |
| `src/ricgraph_topics/classifier.py` | Connects candidate selection and model; accepts up to five unique candidate IDs and stores the model digest plus processing fingerprint. |
| `scripts/evaluate_topics.py` | Compares multiple local models on the same validated input. Stores topics, runtime or error per article, with a human assessment field left blank. No graph mutations. |
| `tests/test_catalog.py`, `tests/test_classifier.py`, `tests/test_ollama.py`, `tests/test_evaluation.py`, `tests/conftest.py` | Tests for cache reuse, model output, errors, HTTP behavior, version checks and the actual evaluation command against a local test server. |
| `README.md`, implementation plan and this report | Updated status, usage, choices, results and limitations. |

## Processing before and after

Previously, the new add-on stopped at an `InputBatch`. Now a single
`AbstractRecord` passes through the classifier as follows:

1. Compute an embedding for the abstract.
2. Select up to twenty candidates from the topic catalog.
3. Send the abstract and candidate names/descriptions to Ollama as data.
   The system prompt explicitly says to ignore instructions in that data.
   The model has no tools or database connection.
4. Request JSON containing up to five unique IDs from the candidate list.
5. Validate the output again in Python. Unknown IDs, duplicates, too many IDs,
   invalid JSON or interrupted responses are errors.
6. Return a `Classification(topic_ids, model_digest, fingerprint)`.

An empty topic selection is valid. A timeout or other error is **not** replaced
with an empty selection or an embedding-only result. Cosine scores are ranking
scores, not probabilities or calibrated confidence scores.

## Embeddings and cache

An existing OpenAlex export with **4,516 topics** was found in the old repository.
It was used as a local catalog snapshot. The old `.npy` cache had no verifiable
manifest and was not reused.

For this trial, we use the already installed `nomic-embed-text:latest` through
Ollama, with `search_document:` for topics and `search_query:` for abstracts.
This differs from the original SentenceTransformer choice: no additional model
needs downloading and model versions can be checked through Ollama. It is a
provisional choice, not evidence of better substantive quality.

The new index has 4,516 vectors with 768 dimensions. Cache identity depends on the
ordered topic IDs, names and descriptions, the embedding model and its digest,
the prefixes and the text format. Changes to content, order or model version
produce a different identity and trigger recomputation. Additional catalog
metadata not used in the embedding text, such as publication counts, does not
affect this identity.

A checksum validates vector contents; corrupt or unknown caches are rebuilt.
The cache is replaced atomically through a temporary file. Abstracts are not
stored in this topic vector cache. The future classification cache per publication
is a separate follow-up step.

## Model versions and errors

- The client reads the actually installed digest at startup and checks it before
  and after every inference. An observed model change invalidates the run.
  Therefore, do not modify or replace model aliases during a run: this detects
  changes around requests, rather than providing a server-wide lock against
  concurrent model management.
- The processing fingerprint includes DOI, category, abstract, effective catalog/
  embedding identity, LLM digest, prompt, inference options and selection limits.
- The default timeout is 120 seconds per HTTP operation. At most one retry is
  allowed by default for transport problems, HTTP 429 and HTTP 5xx. Incorrect
  model JSON is not automatically requested again or stored as a success.
- HTTP requests use only a local loopback endpoint and ignore environment proxies.
  Redirects and models referring to a cloud backend are rejected.
- Embedding requests use `truncate=false`. Chat also has a conservative byte
  budget for the context window; excessively long input produces an error.

The client follows Ollama's official [chat API](https://docs.ollama.com/api/chat),
[embedding API](https://docs.ollama.com/api/embed) and
[model listing API](https://docs.ollama.com/api/tags).

## Local trial: Qwen versus Nemotron

The old Ricgraph harvest files contained no abstracts. For this small trial,
200 candidate articles were therefore requested through the public OpenAlex API
with `sample=200`, `seed=42`, `has_abstract=true` and `has_doi=true`. From these,
the first twenty usable abstracts from twenty different OpenAlex fields were
selected, with lengths between 400 and 6,000 characters. The first attempt with
one hundred candidates yielded nineteen suitable fields, so the sample was
increased. This was not a reharvest or a modification of the existing Ricgraph database.

| Measurement | Qwen `qwen3.8:latest` | Nemotron `nemotron-3.5-lightning:latest` |
|---|---:|---:|
| Technically successful classifications | 20/20 | 20/20 |
| Output/transport errors | 0 | 0 |
| Empty selections | 0 | 0 |
| Median total time per abstract | 4.12 s | 3.62 s |
| Mean total time per abstract | 5.16 s | 4.86 s |
| First abstract, including any model loading | 4.08 s | 27.35 s |
| Mean topics per abstract | 2.15 | 2.15 |
| Distinct selected topics across the trial | 43 | 43 |

Times include candidate selection, model version checks and the model call.
The models ran sequentially on the same computer; this was not an isolated
performance benchmark. The topic sets were identical for **3 of the 20** articles.
Agreement and valid output do not prove substantive correctness.

Model digests used:

- Qwen: `22130167c4c20e20c7b71454612966ca8e8171e9b3cc8ab6ce8aa6cbfec79643`
- Nemotron: `e7a64ff15fb174c42b4f463e5c888c4f2c7b9cabf9e8d65a1c0874405426c1b2`
- Nomic: `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f`

**Model choice remains provisional:** Qwen remains the plan's first candidate;
Nemotron is also technically usable and had a lower median runtime in this trial.
Without human relevance assessment, we do not choose a winner on substantive quality.
Twenty examples are also not a representative quality measurement.

## Repeating the trial

The data, cache and results used are stored only in the ignored directory
`.runtime/classification/`. The repository contains no downloaded models or
complete research abstracts. From the repository, use:

```bash
.runtime/addon-venv/bin/python scripts/evaluate_topics.py \
  --input .runtime/classification/manifest.json \
  --catalog .runtime/classification/topics.jsonl \
  --cache .runtime/classification/embeddings.json \
  --output .runtime/classification/comparison-new.json \
  --models qwen3.8:latest nemotron-3.5-lightning:latest
```

A clean checkout requires your own package installation, local catalog and valid
input manifest; the private runtime is not supplied. `--help` works without model
calls. Model names must exactly match the local Ollama listing. The evaluation
script writes a JSON report and logs counts/status/times, not full abstracts.

The human comparison is stored locally in `.runtime/classification/review.md`,
with article references, the two topic selections and the existing OpenAlex primary
topic. That OpenAlex primary topic is comparison material, not infallible ground
truth. Assessments remain blank until someone fills them in. `comparison.json`
contains the full technical run report; `summary.json` contains the measurements above.

## Tests, review and remaining step

The first 21 contract tests failed because modules were missing and passed after
implementation. Independent review found two important edge cases: default HTTP
proxy behavior and malformed nested server responses. These were reproduced with
failing tests and fixed. An interrupted HTTP response also received a separate
regression test. Tests cover incomplete/truncated model responses, model digest
changes and errors that must not become valid empty selections.

Final verification:

- `python3 -m pytest -q`: **81 passed, 2 skipped**. These are 33 new tests
  alongside the 48 existing tests; the two graph integration tests remain opt-in.
- Ruff formatting and Ruff checks passed on all new Python files.
- `git diff --check` passed.
- Complete local comparison: 20/20 valid results per model.
- After the HTTP adjustments, one abstract was processed again with each real
  model; both checks passed. Evidence is in `.runtime/classification/final-live.json`.
- The evaluation script was also tested as a process from another working
  directory against a local HTTP test server, for both valid output and invalid model JSON.

Human relevance assessment has been requested and remains an open checkpoint;
this change does not claim validated classification quality. Graph integration,
reprocessing after harvests and the Explorer extension are subsequent changes.
