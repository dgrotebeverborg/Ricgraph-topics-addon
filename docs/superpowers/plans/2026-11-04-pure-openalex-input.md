# Pure/OpenAlex 2026 harvest and input plan

> Execute inline with superpowers:executing-plans. User authorized local 2026 harvests and adapting the standalone topics program.

**Goal:** harvest UU research outputs for 2026 into the existing local Ricgraph, then accept their abstract CSVs with deterministic Pure-first selection.
**Architecture:** keep harvest and topics separate. Explicit manifest lists source groups; validate all groups before opening inputs, resolve paths beside manifest, reject within-source conflicts. Select usable Pure records before OpenAlex fallback. Store abstract provenance alongside graph processing state; prevent later OpenAlex-only runs replacing Pure-derived results. Existing OpenAlex manifests remain accepted.
**Stack:** Python, CSV/JSON, Neo4j, pytest; existing branch and private runtime directories retained.

- [ ] Run research-output harvests with --empty_ricgraph no, UU, 2026–2026, fresh per-source directories. Pure uses runtime-only flags excluding unrelated endpoints. OpenAlex runtime copy permits anonymous API calls when key absent (preflight200). Retain source hashes/logs/receipts; inspect actual rows and graph writes, not just exit code.
- [x] Write RED tests for Pure-only input, mixed precedence in either order, fallback when Pure abstract empty, same-source conflicts, unknown/duplicate sources and path validation. Add source to AbstractRecord and resolved input paths to InputBatch. Normalize Pure HTML to text; keep unsupported identifiers reported rather than fabricating DOI.
- [x] Implement manifest parser supporting existing {source,files} or {sources:[{source,files},...]}; allowed pure/openalex only. Include source in classification fingerprint and _rt_abstract_source in graph state. Cross-run lower-priority input is reported separately and never overwrites Pure.
- [ ] Update CLI protected paths and wrapper --source (single-source convenience); provide combined manifest for actual harvest pair and production-targeting settings. Persist one explicit paired manifest to avoid automatic source switching.
- [ ] Test inputs, CLI, provenance transactions and repeat behavior. Full suite and separate opt-in test DB integration. Validate actual harvested CSVs, verify existing DOI targets; bounded real end-to-end sample, then provide full run command. Do not automatically launch many-thousand-publication LLM batch merely to validate parsing.
- [ ] Document per-change files, selected/skipped counts, any harvest failures/limitations and exact commands. Independent final review, fix substantive findings, commit coherent changes.

Fingerprint addition intentionally invalidates pre-provenance classifications once; old graph records with no source are treated as unknown. Pure priority applies even to --reprocess with OpenAlex input, so forcing recomputation cannot silently downgrade source. Lower-priority rows within a combined manifest are reported as superseded, not malformed.

Ruling after real input: Pure export contains one ambiguous DOI. Added explicit conflicts=skip (default error); exclude this DOI from all declared sources and report it. No arbitrary winner. Full suite153passed including live testDB. Harvest remains active; no completion claim yet.
