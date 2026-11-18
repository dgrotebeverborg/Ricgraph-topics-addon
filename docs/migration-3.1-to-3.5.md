# Ricgraph 3.1 to 3.5 while preserving data

Status on 3 November 2026: **upgrade completed and fully validated; Explorer 3.5 is running on port 3030**.

## Starting point

The user wants to upgrade the current installation in `/home/david/ricgraph_venv`.
The existing harvest represents substantial work and must be preserved.
The official 3.5 release requires reinstallation and reharvesting; a direct
data migration is therefore a custom procedure and must first be proven on a restored copy.

The official tag `v3.5` is ready in the sibling directory `../ricgraph-3.5`,
at commit `262c738a74829933667bf64bebcaecfe90578bee`.
The topics code is on branch `feat/ricgraph35-topics-addon`.

## Measured existing state

| Component | Value |
|---|---:|
| Live Neo4j | 5.27.0 Community |
| All nodes | 1,918,945 |
| All directed relationships | 7,119,622 |
| Nodes with label RicgraphNode | 1,907,980 |
| Other nodes, including SciGraph | 10,965 |
| DOI nodes | 101,950 |
| Existing OPENALEX_TOPIC nodes | 4,049 |
| Duplicate `_key` groups within RicgraphNode | 0 |
| RicgraphNode without `_key` | 0 |

The server reports `/var/lib/neo4j/data` as its data directory. The Neo4j binaries
installed on disk are 2025.03.0, while the running process reports 5.27.0.
Backup/restore tools must match the actual source version; do not blindly run
the local binaries against the existing database.

The database contains more than a standard harvest: it includes AFFILIATION nodes,
OpenAlex topic data, SciGraph nodes and relationships such as HAS_TOPIC/ABOUT.
There are 32 local JSON harvest files (~3 GB), but they are not a full backup
of all these graph extensions.

## Specific migration and verification requirements

1. **Identifiers and keys.** In new harvests, 223,900 OPENALEX nodes are named
   OPENALEX_ID_PERS, 196,359 PURE_UUID_PERS become PURE_ID_PERS and
   30,376 PURE_UUID_RESOUT become PURE_ID_RESOUT. The associated `_key` changes
   accordingly. The first exact name/value conflict check found no existing
   destination nodes; a final migration must also check normalized keys
   and case-insensitive collisions before any mutation.
2. **Labels.** All current Ricgraph nodes have only RicgraphNode. 3.5 uses
   RicgraphPersonRoot, RicgraphPerson, RicgraphOrganization and
   RicgraphResearchResult, among others, for queries. Add labels according to the
   3.5 constants; preserve all existing labels and leave non-Ricgraph nodes untouched.
3. **URL properties.** `url_main` and `url_other` are strings on all 1,907,980 Ricgraph
   nodes. 3.5 expects URL lists. Convert existing values without losing information;
   test empty, missing and already converted values.
4. **New fields.** `access`, `license` and `url_asset` are missing. Use explicitly
   unknown/empty values according to the 3.5 conventions. Historical open-access
   status cannot be inferred from missing data.
5. **Local configuration.** Preserve `openalex_domain_id`, `openalex_domain_label`,
   `openalex_field_id`, `openalex_field_label` alongside the 3.5 properties. Do not
   blindly copy or replace the old ini. Keep the full original ini as a private backup.
6. **Data outside the add-on's ownership.** Preserve all properties, sources, history,
   relationship properties, schema objects and non-Ricgraph data. A standard
   Ricgraph CSV export is not sufficient for this without verification.

## Required execution order

1. Arrange a quiet period without harvests/other writers.
2. Make a consistent backup using an appropriate Neo4j method. An ordinary copy
   of active database files does not count as proof of recoverability.
3. Restore the backup in a separate test instance; check counts, relationships,
   custom properties, schema and selected graph paths.
4. Test the conversions on that copy, including stopping on conflicts and rerunning
   without additional changes. Save a before/after report.
5. Start Explorer 3.5 against the migrated copy. Test the homepage, publication search,
   existing relationships and the new topics integration. Check that additional
   existing applications do not depend on the renamed identifiers.
6. Switch the existing installation over during a maintenance window. First stop
   writers and Explorer, take a final backup, run the tested migration, switch
   code/configuration, and check health. Keep the old code/configuration and backup
   available for rollback.
7. Resume harvests only after the checks pass. Newly missing metadata can be
   supplemented selectively later; a full external reharvest is not the default approach.

## Execution with full access

The earlier sandbox restriction has been lifted. A separate Neo4j test server runs
on Bolt 7695 / HTTP 7485. The original server remains on Bolt 7687.

The full logical backup is stored privately in `.runtime/backup-31/`. It contains
all nodes, labels, properties, relationships and relationship properties, plus schema
and file checksums. The source bookmark was identical before and after the export:
there were no commits while the snapshot was being created. This is not a copy of
active database files. The pickle files are exclusively for this trusted, locally
created backup; never load third-party files with this script.

The full backup was restored and checked record by record using deterministic
hashes, counts and original node identities. All original schema objects are also
present on the test server. The code/configuration/package backup is in
`.runtime/install-backup-31/`; runtime files are not committed.

The conversion rejects colliding keys and overwrites nodes only if their properties
and labels still match the version read earlier after a transaction lock is acquired.
A conflict rolls back the entire batch. A restart accepts only exactly original or
exactly converted source records. Before the existing installation is converted,
a full test verification must pass. The verification receipt is tied to hashes of
the script, transformations, backup manifest and category rules. The existing database
is also compared in full after conversion, with an unchanged bookmark during that check.

## Proven on the test copy

- First conversion: 1,907,980 Ricgraph nodes modified; totals of 1,918,945 nodes
  and 7,119,622 relationships preserved.
- Second conversion: zero changes.
- Full comparison with the expected transformation of the backup passed,
  including all additional graph data; bookmark stable during verification.
- 15 tests passed, including real database tests for batch rollback under
  concurrent changes.
- Explorer 3.5 on port 3035: six HTTP checks passed for the homepage,
  DOI search, topics route, publication details/results and person relationships.
  No browser was available for visual inspection. The topics route is still
  the upstream placeholder, not the planned topics add-on.

## Existing installation: completed

`/home/david/ricgraph_venv` now uses the official Ricgraph 3.5 release.
110 upstream files were transferred; additional local files were preserved.
The original Neo4j server and database remained in place; no Neo4j engine
upgrade or external reharvest was performed.

The full verification of the existing database passed: all expected node data
and all relationships match, including extensions. There are still 1,918,945
nodes, 7,119,622 relationships, 101,950 DOI nodes and 4,049 OPENALEX_TOPIC nodes.
The old identifiers were replaced while preserving their counts; the final
check found no missing or duplicate `_key` values.

Explorer runs at <http://127.0.0.1:3030>. The same six HTTP checks pass there;
the version and import path were checked in the existing environment.
The topics add-on has not yet been built. The existence of the upstream topics
route is not evidence of working topic classification or combined topic filters.

### Restarting and evidence files

Explorer was started as a user process, not as a new system service.
After stopping the current Explorer, it can be restarted with:

```bash
cd /home/david/ricgraph_venv
bin/python ricgraph_explorer/ricgraph_explorer.py
```

The test environment uses `.runtime/venv35/bin/python .runtime/start_explorer35.py`
from the add-on repository and the separate Neo4j in `.runtime/neo4j35`.
Private credentials are in `.runtime/test-db.json` and the corresponding ini;
never use these for the existing database. The test copy remains available.

Evidence is in `.runtime/backup-31/restore-verified.json`,
`test-upgrade-verified.json`, `source-conversion.json` and
`source-upgrade-verified.json`, as well as `.runtime/explorer-source-checks.json`
and `.runtime/activation-manifest.json`. The second test conversion log
(`.runtime/test-validation.log`) shows zero changes. The scripts used are also
archived under `.runtime/backup-31/migration-tools/`.

Returning to 3.1 requires **both** restoring the original graph backup to an empty
database and restoring the corresponding old code/configuration/package.
Restoring only the old code against the converted graph is not a rollback path.
The full restore has been proven on a separate database; never restore over
an existing populated graph. Keep the entire access-restricted `.runtime/`
with its backups and execution scripts; it is deliberately excluded from Git.

## Repeatable audit

The script `scripts/migration/audit_ricgraph.py` contains fixed read queries and
processes Neo4j HTTP responses into a report. It does not modify any database
or process credentials.

```bash
python3 scripts/migration/audit_ricgraph.py --print-request \
  --output .runtime/migration/request.json
```

Have an authorized database client execute this request and save the HTTP response.
Authentication remains in local, access-restricted configuration; do not put a
password on the command line or in version control.

```bash
python3 scripts/migration/audit_ricgraph.py \
  --responses .runtime/migration/inventory-response.json \
  --old-config /home/david/ricgraph_venv/ricgraph.ini \
  --new-config ../ricgraph-3.5/ricgraph.ini-sample \
  --output .runtime/migration/audit-report.json
python3 -m pytest -q
```

An audit report explicitly does not constitute a successful migration or backup.
Even if no conflicts are found, `backup_verified` and `ready_for_upgrade` remain `false`.
