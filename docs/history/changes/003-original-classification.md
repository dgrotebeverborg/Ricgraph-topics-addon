# Change 3 — restoring the original classification logic

Date: 3 November 2026.

## Background and agreed correction

Change 2 departed from the original repository: only the whole abstract provided
candidates, from which the LLM then chose. The user asked for the original logic
to be carefully used as the starting point and incorporated into the add-on.
This change therefore restores the three original routes and their score
combination. It does not claim that this approach is demonstrably better.

## What is preserved from the original code

The reference is `legacy/scripts/make_keywords_from_dois.py`, particularly
`classify_abstract_whole`, `classify_abstract_by_sentences`,
`match_llm_topics_to_openalex` and `add_final_keywords_column`.

| Route | Method |
|---|---|
| Whole abstract | Find the five OpenAlex topics with the highest cosine scores. |
| Per sentence | Split on punctuation followed by whitespace. Find the best five topics per sentence, sum their scores per topic and retain the five highest totals. |
| LLM | Ask the model independently for research terms. Match each term to the full OpenAlex catalog using embeddings. The best match contributes to the score; the best three are retained for inspection. |
| Combination | Sum `0.8 × abstract score + 0.6 × sentence total + 1.0 × LLM match score` per topic. Retain up to ten topics. |

As in the old code, scores are rounded to two decimal places before combination.
Sentence scores are **summed first and rounded afterwards**. When several distinct
LLM terms match the same OpenAlex topic, all their best-match scores contribute.
Duplicate LLM terms are merged case-insensitively. The second and third matches
for an LLM term do not contribute to the final score.

In this default method, the LLM therefore does not act as a final judge choosing
from a limited candidate list. It provides an independent source of terms, as
originally intended. Final topics are always IDs from the loaded OpenAlex catalog.

## Files changed

| File | Change |
|---|---|
| `src/ricgraph_topics/classifier.py` | `Classifier` uses the three routes and weights again. `Classification` now also contains the method, per-topic contributions, sentence numbers and LLM term mappings. |
| `src/ricgraph_topics/embeddings.py` | A new `ranked()` method returns both topic ID and cosine score. The earlier `candidates()` interface remains available. |
| `src/ricgraph_topics/candidate_classifier.py` | The different method from change 2 has moved to `CandidateClassifier`, solely as an explicitly selectable comparison variant. |
| `scripts/evaluate_topics.py` | Defaults to `--method original-fusion`; the earlier variant is available as `--method candidate-llm`. Reports state the method. |
| `tests/test_original_fusion.py` | Tests for routes, contributions, rounding, candidate truncation, duplicate terms, error handling and fingerprints. One test runs the actual old merging function for comparison. |
| `tests/test_classifier.py`, `tests/test_evaluation.py` | Tests for the earlier variant remain; the evaluation command tests both methods and the new default. |
| Design, implementation plan and README | Record the user's correction and the current default. |

## Deliberate differences and their reasons

- **No silent LLM fallback.** When an LLM error or empty output occurred, the old
  code filled the LLM column with embedding results. This counts the same information
  as additional LLM evidence. An error is now propagated. A valid empty term list
  gives zero LLM contribution; abstract and sentence scores remain.
- **Explicit operation without an LLM.** `Classifier(index, None)` uses only abstract
  and sentence scores. This gets a different fingerprint from an enabled LLM
  returning an empty list. No LLM success is recorded.
- **JSON instead of comma-separated text.** This keeps a term containing a comma
  intact and allows invalid response formats to be rejected.
- **Stable IDs instead of names.** Topic names can change. Combination and final
  linking therefore use OpenAlex IDs.
- **Tied scores:** topic ID determines order. The old final ranking preserved
  insertion order, starting with LLM matches. Ties around position ten can therefore
  result in a different selected topic. The fixed tie-break is explicit and reproducible.
- **The whole abstract for the LLM.** The old code sent at most 300 words. Text is
  no longer silently truncated; excessively large input receives a context error.
- **Local models provisionally retained.** Nomic and local Ollama replace the
  original MiniLM/Willma combination. The current topic index also uses name and
  description instead of the old text format with hierarchy labels. This restores
  the original calculation method, not bit-for-bit identical results.

The fingerprint includes the method, catalog/embedding identity, model digest,
LLM prompt, options, limits, weights, sentence splitting and rounding rule.
A result from the previous method is therefore not mistaken for a result from
the restored method.

## What the scores mean and do not mean

The score is a weighted ranking, not a probability. Summation can make it exceed 1.
Repetition in an abstract or several similar LLM terms can give a topic more
weight. Simple sentence splitting can also put a boundary in the wrong place at
abbreviations. These properties were deliberately not redesigned at the same time:
the original approach was restored first.

As originally, there is no minimum relevance threshold before the top ten.
Weak matches can therefore also be included. This requires substantive assessment
before targeted adjustments to weights, counts or thresholds.

## Trial and assessment

The same twenty abstracts from change 2 were processed again by Qwen and Nemotron,
with the same local catalog and embedding cache. Previous results are preserved.
New files:

- `.runtime/classification/comparison-fusion.json`: full results, including
  individual scores and LLM term mappings.
- `.runtime/classification/review-fusion.md`: readable topic comparison per DOI,
  including the previously added Dutch summaries.
- `.runtime/classification/evaluation-fusion.log`: progress and runtimes.

The previous `review.md` describes the earlier candidate method. Its assessments
are not automatically carried over to the new topic selections.

```bash
.runtime/addon-venv/bin/python scripts/evaluate_topics.py \
  --input .runtime/classification/manifest.json \
  --catalog .runtime/classification/topics.jsonl \
  --cache .runtime/classification/embeddings.json \
  --output .runtime/classification/comparison-fusion-new.json \
  --models qwen3.8:latest nemotron-3.5-lightning:latest \
  --method original-fusion
```

Use `--method candidate-llm` for the earlier variant. Human assessment of both
methods and a final model choice remain open; technical output is not evidence
of better topic relevance.

## Verification and impact

Twelve tests initially failed because the restored logic was missing. They were
then run with the implementation. The first test revealed that the manually
recorded expected order was wrong: 1.31 belongs before 1.30. That expectation was
corrected, and a separate test confirms the ranking with the actual original
function. Additional tests protect the top-five sentence limit, rounding after
aggregation and multiple LLM terms matching the same topic.

Independent review found no major or critical deviations. The differences in ties
and the former 300-word limit are explicitly described above.

Final results:

- **99 tests passed, 2 skipped** with `python3 -m pytest -q`. The two database
  integration tests deliberately remain opt-in; this change writes nothing to the graph.
- Ruff checks and `git diff --check` passed.
- Qwen: **20/20 technically successful**, median 5.00 seconds per abstract,
  mean 9.6 final topics and 188 distinct topics across the trial.
- Nemotron: **20/20 technically successful**, median 3.40 seconds per abstract,
  mean 9.0 final topics and 178 distinct topics across the trial.
- The new assessment file contains twenty existing summaries and forty tables
  with individual score contributions. The old file is preserved.

These larger topic counts result from the restored combination and the maximum
of ten final topics; they do not prove better coverage or relevance.
Human assessment and the final model choice remain open.

This change does not modify the running Ricgraph database or Explorer.
No new topics are linked to publications in the graph yet.
