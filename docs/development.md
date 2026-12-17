# Technical conventions for the add-on

## Graph adapter (change 4)

- An existing DOI is required: `_key = doi.lower().replace('|', '_') + '|doi'`.
- OpenAlex topic identity follows the existing graph: `value=T123`,
  `name=OPENALEX_TOPIC`, `_key=t123|openalex_topic`. The full OpenAlex URL
  is the stable topic ID within the add-on.
- Shared topic nodes are reused. Only new nodes receive the standard
  Ricgraph properties; existing names/comments/sources are not replaced.
  The add-on label `RicgraphTopicsTopic` and properties `_rt_topic_id`, `_rt_name` and
  `_rt_name_lower` support the add-on's display and name updates.
- Only `LINKS_TO` relationships with `_rt_owner=ricgraph-topics-addon/v1` belong
  to the add-on. Both directions are stored according to Ricgraph conventions.
  Other relationships are never removed; shared topic nodes are also retained.
- DOI properties `_rt_fingerprint`, `_rt_topic_ids`, `_rt_revision`, `_rt_method`
  and `_rt_model_digest` describe only the add-on's most recent successful processing.
  No abstracts or LLM terms are stored in the graph.
- Replacement of add-on relationships and state takes place in one Neo4j transaction.
  An add-on control node serializes short write transactions. Comparing both
  the fingerprint and revision read earlier prevents overwriting a newer run,
  even during forced reclassification with the same fingerprint.
- Add-on constraints have a `ricgraph_topics_` prefix; no global constraints
  are added to existing Ricgraph labels. The adapter checks for duplicate
  keys and rejects ambiguous identity.
- `get_state` also checks whether the add-on's forward and reverse relationships
  still match the stored topic list. Missing materialized results can be
  restored from the classification cache.
- Integration tests are opt-in, read `.runtime/test-db.json`, accept only
  port 7695 and check that the database identity differs from the source.


## Test a MiniLM harvest through to Explorer

Install the add-on with the `minilm` extra and pytest in a Python 3.11 environment.
Cache the model once by running the [classifier example](../README.md#2-generate-topics-from-your-harvest).
Use a local Neo4j distribution with `bin/neo4j` and `bin/neo4j-admin` plus its supported JDK.

```bash
RICGRAPH_TEST_NEO4J_HOME=/path/to/neo4j .venv/bin/python -m pytest -q tests/integration/test_minilm_to_explorer.py
```

The test starts its own authenticated database under pytest's temporary directory.
It classifies one CSV offline, previews and applies the JSONL import, repeats the import,
and checks search, topic selection and item detail on the Explorer Topics page.
