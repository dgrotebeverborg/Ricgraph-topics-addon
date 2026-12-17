# Change 4 — safely storing topics in Ricgraph

The user postponed substantive assessment and asked to build the remaining
functionality first. This step stores results alongside existing publications.

## Change

- `identity.py` follows the Ricgraph key convention for DOI and OPENALEX_TOPIC.
- `graph.py` reads the existing Ricgraph ini and uses the Neo4j driver. New topic
  nodes are ordinary Ricgraph nodes; existing topics are reused.
- Only the add-on's own `LINKS_TO` relationships are replaced in both directions.
  Other relationships and existing shared node properties are preserved.
- Relationships and processing status are stored in a single transaction. A
  dedicated lock node serializes short write transactions; fingerprint plus revision
  prevents overwriting a classification that has since been updated.
- An empty classification is stored explicitly. An unknown DOI or ambiguous topic
  key produces an error. No new publications are created.
- The status check detects missing or duplicate relationships owned by the add-on,
  allowing a subsequent run to restore materialization from the cache.

The complete data model is in [development.md](../../development.md).
No abstracts or generated LLM terms are stored in the graph.

## Verification and impact

Six real Neo4j integration tests pass on the separate test database, including
rollback after removal of old relationships, preservation of external relationships,
renaming with stable identity and rejection of stale updates with the same
fingerprint but a different revision. Database identity is compared with the
original database before testing. Test fixtures are cleaned up.

The tests are opt-in through `RICGRAPH_TEST_MIGRATION_DB=1`. The running database
on 7687 was not modified; this verification used only the test instance on 7695.

## Additional check during end-to-end integration

An additional regression test removes the DOI through a concurrent harvest between
reading and storing. The adapter now also checks the number of DOI statuses actually
stored. A vanished DOI produces an error and rollback, never a false success message
or leftover new topic nodes. Seven graph adapter tests pass, including this scenario.
The shared test fixture is now in `conftest.py`.
