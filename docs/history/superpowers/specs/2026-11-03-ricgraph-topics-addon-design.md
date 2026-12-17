# Ricgraph Topics add-on: design

Status: execution approved; updated to preserve existing harvest data, 3 November 2026.

## Goal and agreed scope

A separately installable add-on for Ricgraph 3.5 that classifies abstracts after a
successful harvest and adds DOI-topic relationships to the existing graph.
A subsequent run processes only new or changed input.
An Explorer extension makes these results searchable.

The user has confirmed that the first Explorer version lets users search/select
topics, shows publications matching ALL selected topics and displays the assigned
topics for each publication. People and organizations are outside the scope of
the new add-on. The user then explicitly requested upgrading the existing
3.1 installation to 3.5 while preserving the data already harvested. An adjacent
3.5 environment serves only as the migration trial and test environment;
the ultimate goal is to switch the existing installation, not harvest everything again.
During preparation, 3.1 remains available as a fallback. Existing people,
organizations, topics, affiliations and SciGraph data must be preserved.

## Prerequisite: migration preserving data

- First create an inventory and a restorable database backup including all labels,
  properties, relationships and schema objects. A copy of active database files
  does not count as a reliable backup.
- The live HTTP audit shows Neo4j 5.27.0 Community; the local system binaries are
  2025.03.0. Establish the actual server location/backup method before physical
  restoration; do not confuse these installations.
- Test restoration on a copy and check counts, schema and custom data.
- Investigate migration of identifier names/_key, category labels, URL lists and
  new optional fields. Missing historical license/access data remains
  explicitly unknown; do not fill it with fabricated values.
- Preserve the additional OpenAlex domain/field properties from the local ini.
- A key conflict or ambiguous conversion stops the migration before writes.
- Switch the existing installation only after successful restoration and migration
  trials; no irreversible deletion of old code, configuration or data.
- Rereading local JSON harvest files is a possible supplementary route,
  not proof that all existing graph data can be reconstructed from them.

## Proposed technical choices

- Develop against the official tag `v3.5`, commit
  `262c738a74829933667bf64bebcaecfe90578bee`; verify the tag/commit again beforehand.
  The previously examined main commit `f937dcb` changes only `CITATION.cff` afterward.
- A separate checkout, Python environment and Neo4j test instance. Explorer
  on loopback port 3035; test Neo4j on loopback ports 7485/7695 if available.
  Do not reuse the existing database as a test environment.
- Python package `ricgraph_topics` in this repository, with CLI and separate
  adapters for input, model, graph and Explorer. Existing scripts remain
  available as references; new functionality gets one shared core.
- Ricgraph 3.5 abstract CSVs are the primary input: `NAME`, `CATEGORY`,
  `VALUE`, `ABSTRACT`. `NAME=DOI`; no full texts in the graph.
- Extension 4 November 2026: explicit Pure and OpenAlex source groups. Pure
  first, OpenAlex as a supplement. Source is part of the fingerprint and graph state;
  a later OpenAlex-only run cannot overwrite a Pure result. Within-source conflicts
  produce an error by default; explicit conflicts=skip excludes the DOI from all sources.
  See change 9 and the implementation plan of 4 November for details.
- Ollama locally. `qwen3.8:latest` is the first candidate, Nemotron is the
  comparison. Model choice is provisional until the substantive trial. The actual
  model digest, prompt version, topic catalog and embedding model belong to each run.
- **User correction 3 November 2026:** the original three routes are
  the starting point: top five for the entire abstract, summed top-five scores per
  sentence (then top five again), and independently generated LLM terms matched
  to OpenAlex. Weights 0.8 / 0.6 / 1.0; at most ten final topics.
  Top-1 matches of LLM terms contribute; the top three remain inspectable.
  Rounding to two decimal places before combination is retained. The previous
  abstract-candidate/LLM-selection method is only an explicit comparison variant.
  See `docs/history/changes/003-original-classification.md` for documented differences.
  No silent LLM fallback; no claim that scores are probabilities.
- The first version supports Neo4j; Memgraph compatibility is not promised.
- A local SQLite classification cache stores validated model results under
  `(DOI, abstract-hash, pipeline-fingerprint)`, outside the graph. After a harvest
  that rebuilds the graph, existing classifications can thus be relinked without
  giving all abstracts to the LLM again. This cache contains
  hashes, topic IDs and provenance, not full abstracts.
- The integration uses Ricgraph's database configuration, driver and key
  conventions. Where multiple mutations must be atomic, the adapter uses
  one explicit driver transaction. No sequence of separate autocommits.
- Explorer uses the existing Topics blueprint extension point. A small,
  auditable installation change activates the add-on; no complete
  Explorer fork and no global import tricks. Standard Explorer still
  starts when the add-on is not installed.

## Behavior with repeated harvests

1. Read a manifest containing only output from the current successful harvest. Use
   a separate output directory for each harvest run: the upstream OpenAlex harvester
   writes no new CSV when there are zero abstracts and may otherwise leave an old CSV.
   No output means an empty batch, never reuse of an older file.
   Removal from one file does NOT mean a publication should disappear from Ricgraph.
2. Normalize DOIs and whitespace in abstracts. Missing DOI/abstract is
   skipped with a reason. Identical duplicate input is merged;
   conflicting abstracts for the same DOI in the same batch are reported as
   a conflict, not silently overwritten.
3. Calculate a SHA-256 fingerprint over the abstract and full pipeline configuration.
   Compare it with the last successfully stored processing of that DOI.
4. Unchanged and already present in the graph: no model call and no graph mutation.
   If graph state is missing, for example after a full reharvest, first look up
   the exact fingerprint in the local classification cache and relink it.
   Only a cache miss requires a new classification.
   `--reprocess` enables explicit reprocessing that bypasses the cache.
5. Validate LLM output as a list of at most ten nonempty research terms;
   merge identical terms case-insensitively and match them through embeddings
   to official OpenAlex IDs. An empty term list is valid and yields zero
   LLM contribution; abstract and sentence contributions remain. A network error,
   timeout or invalid JSON is an error and does not lead to a silent fallback.
6. Require the DOI node from the harvest to exist already. Missing DOIs receive
   an error status; the add-on does not create new publications on its own.
7. Store a validated classification in the local cache; this is not yet
   proof of a successful graph write. Within one graph transaction, replace
   only the relationships owned by this add-on, write
   the new relationships and mark the DOI as successful with fingerprint/provenance.
   Existing topics/relationships from other sources are preserved.
8. After a crash before commit, the old state remains intact. After commit but
   before the run report, we recognize the successful graph state and do not classify
   again. A second concurrent writer is rejected or serialized;
   the graph commit also checks the expected previous fingerprint.

The graph adapter must explicitly choose how ownership is recorded on Ricgraph's
relationships. Ownership on the shared TOPIC node alone is insufficient.
The test proves preservation of relationships from other sources, including for the same topic.
TOPIC identity uses OpenAlex-ID; display names may change. The mapping
to Ricgraph's `name/value/_key` conventions is defined in the adapter and
tested with the actual 3.5 queries.

## Explorer

- Connect to `/topicspage/` and the existing Topics button.
- Searchable topic selection; at most 10 selections, AND logic.
- Publication list with DOI link and assigned topics; clearly indicate empty results.
- Page limit and explicit next page; no unbounded graph scan per request.
- No model calls while browsing.
- All input as query parameters; escape HTML. Topic IDs remain stable when
  names change. The page reads current topic data after an enrichment run.
- Ricgraph's cached categories may require a refresh/restart of the homepage button
  after the first import. Installation/run instructions describe this explicitly.

## Harvest integration and operations

An explicit runner executes `harvest && topics`. A failed harvest does not start
topic processing. The harvest remains successful if the follow-up step fails, but the
runner reports a separate topics error and a nonzero exit code.
Topics can be resumed independently without harvesting again.

Per run: counts read, new, changed, skipped, failed and successful;
elapsed time, model digest and pipeline fingerprint. No keys or full
abstracts in standard logs. Credentials remain in ignored local configuration.
CSV results are auditable exports, not a transaction log. The local
classification cache and graph state have different roles: reuse of
model work and proof that a classification has been applied in this graph, respectively.

## Acceptance

- 3.5 Explorer reachable on its own port and connected to the test database.
- Small harvest-shaped dataset with existing DOI nodes completes the entire chain.
- Second identical run: zero LLM calls, zero new nodes/relationships.
- One changed abstract: only that DOI reprocessed; old owned relationships
  replaced, relationships from other sources unchanged.
- New DOI from the next harvest is processed correctly.
- After a full rebuild of the test graph, cached classifications are
  relinked without LLM calls. Topics are linked only to existing DOIs.
- A successful harvest without abstracts does not use an old CSV from a previous run.
- A manifest for an unsupported abstract source is rejected without mutations.
- Fault injection before/after commit and invalid model output do not lose previously
  successful results; resuming is safe.
- A model or catalog change is not mistaken for an unchanged run.
- Topic selection in Explorer shows the correct intersection and per-publication topics.
- Substantive review of 20 varied abstracts. Three earlier
  crystallography abstracts are a regression example, not a representative benchmark.
- Live production harvest and final switchover only after the small complete
  chain has been reviewed. No automatic deletion of old installations/data.

## Execution and limitations

Execute in separate, tested steps. The environment allows writing in
the current workspace and `/tmp`. The standard Podman command could not yet
start here: `/run/user/1000/libpod` is read-only inside the sandbox. A separate
database is therefore an infrastructure dependency that must be investigated explicitly.
Docker is also inaccessible here. Local Neo4j 2025.03.0 binaries
and Java 21 are available; investigate a standalone instance with its own HOME/CONF,
its own data/logs and the loopback ports listed above as an alternative;
without that database, unit tests and dry-runs may continue, but no live import claim.
