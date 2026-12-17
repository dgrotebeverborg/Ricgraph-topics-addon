# Evaluation: separating technical checks from content quality

## Current status — 17 November 2026

The current workflow uses the local OpenAlex v2 classifier with a score > 0.10 and
at most four topics. The [larger AI trial](history/changes/015-expanded-review.md) covers
60 new items and 20 additional software title checks. Subsequently, at the user's
request, [8,946 items with 12,751 assignments were written to Ricgraph](history/changes/016-bulk-import-2026.md).
The import and repeat check succeeded technically; human content validation and
visual browser acceptance testing have not been completed. No live Explorer
server was started for this import. The earlier evaluations below describe
the development process and legacy classification.

## Earlier evaluations

At the user's request, human assessment of the topics has been postponed.
No winner in terms of content quality has been established between Qwen and Nemotron.
The earlier comparison with twenty abstracts per model and the original fusion is
in [change 3](history/changes/003-original-classification.md). The private
`.runtime/classification/review-fusion.md` contains the summary, topics and
LLM terms for each DOI. Human assessments are still pending; there are no reviewers
or assessed borderline cases to report.

The functional trial at that stage uses three existing test DOIs with abstracts
from OpenAlex, the local catalog of 4516 topics and Qwen with Nomic embeddings.
Fingerprints, model digests, the selection and run reports are saved under
`.runtime/functional-demo/`. This is a technical trial, not a representative
quality measurement: three initial classifications, zero LLM calls on repetition,
recovery from cache and visible AND results in the Explorer.

Before a final model choice is made, the user will assess the suitability of
both models on the same abstracts. The production topics rollout has not yet
been performed. Visual browser acceptance testing is also still pending; actual
HTTP, template and database checks have been performed.

## New comparison with OpenAlex — 4 November 2026

At the user's request, a new set of 100 publications was assembled, with 50 Pure
and 50 OpenAlex abstracts from the 2026 harvest, without overlap with earlier trial
sets. The assessment compares the topics assigned by OpenAlex with our Qwen results.
For each DOI, the source links and original harvested abstract are in
`.runtime/review-100-20261104/review.md`. This is the new assessment set; the
old twenty-article comparison is retained as an earlier model trial.

The reading view contains the abstract with only HTML and excess whitespace
removed. The separate verbatim source blocks were removed from the Markdown file
at a follow-up request; the original values remain stored locally.
All human judgments remain pending. See [change 10](history/changes/010-review-100.md)
for selection, method and reproducibility.

The new run is complete: 100/100 succeeded, zero errors. The file contains 300
OpenAlex assignments and 969 assignments from our method; this difference in counts
is not a quality measure. All original abstract values were checked against their
exact harvest row.

At a follow-up request, Codex assessed all one hundred complete topic lists
based on the abstracts, checking the catalog when topic labels were uncertain.
The AI judgments and explanations appear for each article in the same Markdown file.
OpenAlex: 91 suitable, 9 partly suitable, 0 unsuitable. Our method: 5 suitable,
92 partly suitable, 3 unsuitable. This is not measured accuracy or human
validation; the lists also differ in length. Human assessment remains pending.
See [change 11](history/changes/011-ai-review-100.md) for the rubric,
findings and verification.
