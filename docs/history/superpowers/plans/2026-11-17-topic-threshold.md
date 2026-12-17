# Topic threshold implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline; verify with TDD.

**Goal:** Select scores strictly above 0.10, with at most four topics.
**Architecture:** Classifier retains four genuine topics. Artifact export optionally
applies and records a validated selection policy; CLI enables it by default.
**Tech Stack:** Python, pytest, existing OpenAlex v2 CPU runtime.
**Spec:** `docs/history/superpowers/specs/2026-11-17-topic-threshold-design.md`

## Global Constraints

- Strict `score > threshold`; default 0.10, max 4; no forced primary fallback.
- Existing artifacts and primary-only API callers remain supported.
- No database writes or model/taxonomy changes.

## Review Focus

- Exact boundary 0.10 excluded; zero selected is valid.
- Sentinel among top predictions must not consume a topic slot.
- Four-topic files must validate and import through the existing reader.
- Invalid/NaN thresholds and invalid maxima rejected before model loading.
- Selection policy is sealed; human edits remain limited to existing fields.

### Task 1: Selection through classifier, artifacts and CLI

Files: `openalex_classifier.py`, `artifacts.py`, `cli.py`, corresponding tests.
Interfaces: `create_artifact(..., selection_policy=None)` and
`export_classifications(..., selection_policy=None)`; policy contains
`threshold` and `max_topics`, recorded in provenance with strict operator.

- [x] Add tests for fourth candidate, sentinel slot, strict boundary, empty
  result, maximum four, invalid policy, round-trip and CLI behavior.
- [x] Run affected pytest files and observe missing behavior failures.
- [x] Implement minimal behavior; update README and file-workflow guide.
- [x] Run full pytest suite and inspect any skipped integration tests.

### Task 2: Repeat the 15-item experiment

Files: ignored runtime outputs and workspace-root HTML comparison.

- [x] Run fresh CPU classification with threshold 0.10/max 4.
- [x] Verify identities/inputs equal the preceding 15-item experiment.
- [x] Generate HTML showing topic scores, selection and source description,
  plus prior top1/top3 variants. Do not copy old AI judgments onto changed lists.
- [x] Validate artifacts and all selections independently; inspect summary counts.
- [x] Review final diff and report checks and limitations; leave changes reviewable.

## Execution evidence

Implemented in the existing linked worktree `feat/topics-file-workflow`; copied
the reviewed changes into the original feature checkout after confirming its
tracked files were unchanged. No commit, merge, database import or deployment.
Baseline: 182 passed, 18 skipped. RED: 16 failures in affected tests for missing
behavior. Final suite: 205 passed, 18 skipped; Ruff passed. Local HTTP tests need
sandbox escalation to open loopback sockets; the rerun passed with that permission.
A separate read-only code reviewer found no actionable correctness issues.
Existing opt-in database tests remain skipped; no new live import was claimed.

The new 15-item CPU experiment selected 27 topics: 6 items with 1, 7 with 2,
1 with 3 and 1 with 4. All identities and full input strings match the preceding
experiment. Fourth selected candidate T12736 was separately read and assessed.
The HTML and JSON evaluation are generated runtime artifacts; human review stays
open. The threshold is a practical selection heuristic, not validated relevance.
