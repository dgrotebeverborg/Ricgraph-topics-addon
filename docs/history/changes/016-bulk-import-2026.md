# 016 — Large-scale topic import into Ricgraph

At the user's request, actual writes were made to the existing Ricgraph database
on 17 November 2026. Scope is the existing 2026 Pure/OpenAlex harvest with
descriptions of at least 80 characters after excluding URLs. Pure takes priority
over OpenAlex. RSD input from the earlier software trial was not disguised as Pure
and is not part of this import. No new harvest was performed.

## Result

- 9,321 source candidates after input validation and source priority.
- 365 category mismatches with existing graph nodes excluded; categories were
  not changed to pass validation.
- 8,956 items classified with the local OpenAlex v2 classifier on GPU.
- 10 empty selections set to skip: existing topic assignments remain intact there.
- **8,946 items written, 12,751 topic assignments, 0 import errors.**
- The add-on had 3 processed items before this import and now has 8,946;
  the previous 3 are included in this batch and were updated with the new method.
- 4,652 Pure and 4,294 OpenAlex input records imported.
- Including 5,495 journal articles, 476 datasets, 98 software items and 22 media
  items. Other categories are listed in the local verification report.

The GPU turned out to be available outside the sandbox. The model run took about
30 minutes. Source files, weights and taxonomy were recorded with hashes.
Selection uses score **strictly > 0.10**, up to four topics. Model text was truncated
in 2,783 of the 8,956 classifications. These are automatic assignments;
the earlier qualitative AI assessments are not human validation.

## Execution and protection

1. Checked existing identity, full identifier and category against the production
   database on localhost:7687 in advance.
2. The official dry run: 8,946 possible writes, 10 skips, 0 errors, 0 writes.
3. Snapshot of the affected nodes, all original properties, directed external
   relationships with properties, existing add-on-owned topic relationships and topic nodes.
4. Import in 19 partitions: first 100, then up to 500 items per partition.
   Before proceeding, each partition was checked for topics, both relationship
   directions, preservation of original node properties and exact contents of external relationships.
5. The saved baseline revision is tied to the existing optimistic transaction
   check; intervening add-on changes are rejected.
6. Repeated dry run across all partitions: **8,946 unchanged, 0 would_write,
   0 failed**. Full independent database verification then passed.

Only relationships belonging to `ricgraph-topics-addon/v1` are replaced.
Source-owned topic relationships and author/organization links are preserved.
No new research items were created and no existing item categories were changed.
Shared topic nodes are reused; classification provenance is stored in the add-on's
own `_rt_*` properties and the result files.

## Verification and limitations

- Full suite including the separate test database: **223 passed**.
  The test server ran only on 7695, with a different database identity.
- Four initially failing regression checks for bulk safeguards passed after
  correction; five checks pass, including a real test import.
- Code review identified protection against intervening changes, comparison of
  external relationship contents and resuming classification after partial file
  publication or an interrupted final cache line. These were strengthened.
- Final production verification confirms all 8,946 selected topic lists,
  forward and reverse relationships and preservation of original properties/relationships.
- Current Explorer code was checked through Flask against the production database:
  Topics add-on homepage, details for four item types and AND selection.
  No live Explorer server was started; no visual browser acceptance is claimed.

The temporary test server was initially unreachable; the first test attempts
were therefore not successful runs. A bounded test process then kept the separate
server alive in the foreground with Java 21; the full suite passed.

## Evidence files

- Workspace root: `topics-import-2026.html` with counts and examples.
- Private run directory `.runtime/bulk-20261117/`: preparation, source/graph-exclusions,
  `classified.json`, `import-ready.json`, `import-plan.json`, the 19 batch files,
  per-batch reports, `repeat-dry-run.json`, `verification.json` and execution logs.
- `before-import.json` contains the snapshot for this import; this is not a full
  backup of the entire database. Its hash is in import-plan and verification.
- The saved partitions are the artifacts actually imported. Use them for an
  identical repeat check; the overall classification file is the original source
  result before partitioning.

The runtime scripts are local execution helpers; product code was not changed for
this import. Further substantive assessment and expanded RSD input support remain
separate tasks.
