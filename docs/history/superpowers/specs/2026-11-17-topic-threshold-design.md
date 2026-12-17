# Topic selection above a threshold

The user chooses a score **> 0.10**, with at most four topics, instead of one
primary topic or always three. Do not change the model or taxonomy. The file-first
route selects from at most four genuine topic candidates; the sentinel does
not count as a topic and still produces `not_classifiable` when it has the highest score.
No score above the threshold means an empty selection, with no fallback.

The CLI gets `--threshold` (default 0.10) and `--max-topics` (default 4,
an integer from 1–4). Only finite thresholds between 0 and 1 are valid. Store the
selection rule in provenance. Without an explicit selection rule, the generic
artifact API retains the previous primary-only behavior for existing callers.
Old result files remain readable; new files may contain four candidates.
Manual review still changes only decision/selected_topic_ids.

Alternatives: always top 1 is too limited; always top 3 demonstrably adds incorrect
subjects. The chosen threshold is a practical trial rule, not a measured
relevance boundary: model probabilities remain probabilities for alternative primary topics.

Repeat the CPU trial with the same 15 items and create an HTML file in the
workspace root showing selected and rejected candidates, alongside the previous variants.
No database import. With an empty include selection, existing import semantics
still apply: owned topic relationships are removed; this must remain visible.

Approved functional choice: user messages of 17 November 2026,
“> threshold … max 4” and “>0.1”. Implementation details are the agent's choices.
