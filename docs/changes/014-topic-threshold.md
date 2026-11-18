# 014 — Topics above a threshold, up to four

As requested, the default for the file-first `classify` command changed from one
primary topic to **score > 0.10, up to four topics**. Exactly 0.10 is excluded;
there is no filling up to four and no fallback to a primary topic for an empty
selection. Configurable with `--threshold` and `--max-topics` (1–4). The classifier
retains four actual topic candidates; the unclassifiable outcome does not consume
a slot. If that outcome ranks first, the record remains unclassifiable.

The chosen rule is stored under `provenance.selection_policy` and covered by the
integrity check. Old files with up to three candidates remain importable.
Without an explicit selection_policy, the generic artifact API retains the old
primary-only behavior. Import uses only the saved selection. As before, an empty
selection with include removes existing relationships owned by the add-on;
skip preserves them. The legacy `run` route was not modified.

## Verification on 17 November 2026

- First 16 targeted test failures for missing behavior, then green.
- Full suite: 205 passed, 18 skipped (existing opt-in integration tests).
- Ruff and git diff --check passed; separate code review with no findings.
- The same 15 Pure items classified locally again on CPU: 4 datasets,
  1 software item, 10 media items. 27 assignments: 6 items with one topic,
  7 with two, 1 with three and 1 with four. No database import performed.
- Comparison in workspace root `topics-drempel-010-max4.html`;
  result/report/script in `.runtime/threshold-20261117/` in the
  `ricgraph-topics-file-workflow` worktree.

The trial shows that the threshold removes many irrelevant additions, but can
also exclude useful secondary topics. Some unsuitable topics still score above
0.10. Software with only a title remains insufficiently assessable.
The AI judgments are qualitative; human validation and production rollout remain open.
