import pytest


def result(ids=("https://openalex.org/T999999991",), fp="first"):
    from ricgraph_topics.classifier import Classification

    return Classification(ids, "model", fp, "original-fusion-v1")


def record(doi):
    from ricgraph_topics.models import AbstractRecord

    return AbstractRecord(doi, "journal article", "private abstract")


def test_atomic_replace_preserves_foreign_relations_and_shared_properties(store):
    graph, doi = store
    graph.replace_topics(record(doi), result(), None)
    state = graph.get_state(doi)
    assert state.materialized
    graph.driver.execute_query(
        "MATCH(d:RicgraphNode {_key:$key})-[r:LINKS_TO]->(t:RicgraphTopicsTopic) CREATE(d)-[:LINKS_TO {foreign:true}]->(t) SET t.comment='External name'",
        key=doi + "|doi",
        database_="neo4j",
    )
    graph.replace_topics(
        record(doi), result(("https://openalex.org/T999999992",), "second"), state
    )
    rows = graph.driver.execute_query(
        "MATCH(d:RicgraphNode {_key:$key})-[r:LINKS_TO {foreign:true}]->(t) RETURN t.comment AS name",
        key=doi + "|doi",
        database_="neo4j",
    )[0]
    assert rows[0]["name"] == "External name"
    assert graph.get_state(doi).topic_ids == ("https://openalex.org/T999999992",)


def test_stale_update_rolls_back_and_empty_selection_is_saved(store):
    from ricgraph_topics.graph import StaleState

    graph, doi = store
    graph.replace_topics(record(doi), result(), None)
    old = graph.get_state(doi)
    graph.replace_topics(record(doi), result((), "empty"), old)
    with pytest.raises(StaleState):
        graph.replace_topics(record(doi), result(), old)
    current = graph.get_state(doi)
    assert (
        current.fingerprint == "empty"
        and current.topic_ids == ()
        and current.materialized
    )


def test_missing_doi_and_unknown_topic_cannot_modify_graph(store):
    from ricgraph_topics.graph import MissingPublication, GraphError

    graph, doi = store
    with pytest.raises(MissingPublication):
        graph.replace_topics(record(doi + "missing"), result(), None)
    graph.replace_topics(record(doi), result(), None)
    state = graph.get_state(doi)
    with pytest.raises(GraphError):
        graph.replace_topics(
            record(doi), result(("https://openalex.org/T000",), "bad"), state
        )
    assert graph.get_state(doi) == state


def test_same_fingerprint_new_revision_rejects_stale_and_detects_missing_edges(store):
    from ricgraph_topics.graph import StaleState

    graph, doi = store
    graph.replace_topics(record(doi), result(), None)
    state = graph.get_state(doi)
    graph.replace_topics(record(doi), result(), state)
    with pytest.raises(StaleState):
        graph.replace_topics(record(doi), result(), state)
    graph.driver.execute_query(
        "MATCH(d:RicgraphNode {_key:$key})-[r:LINKS_TO {_rt_owner:$owner}]->() DELETE r",
        key=doi + "|doi",
        owner=graph.owner,
        database_="neo4j",
    )
    assert not graph.get_state(doi).materialized


def test_topic_rename_reuses_node_and_updates_only_addon_name(store):
    from ricgraph_topics.catalog import Topic

    graph, doi = store
    graph.replace_topics(record(doi), result(), None)
    state = graph.get_state(doi)
    graph.topics["https://openalex.org/T999999991"] = Topic(
        "https://openalex.org/T999999991", "New name", "test"
    )
    graph.replace_topics(record(doi), result(), state)
    rows = graph.driver.execute_query(
        "MATCH(n:RicgraphTopicsTopic {_rt_topic_id:$id}) RETURN count(n) AS count,collect(n._rt_name) AS names",
        id="https://openalex.org/T999999991",
        database_="neo4j",
    )[0]
    assert rows[0]["count"] == 1 and rows[0]["names"] == ["New name"]


def test_transaction_failure_after_deleting_edges_restores_old_state(store):
    from ricgraph_topics.graph import GraphError

    graph, doi = store
    graph.replace_topics(record(doi), result(), None)
    old = graph.get_state(doi)
    graph.driver.execute_query(
        "CREATE(:RicgraphNode {_key:'t999999992|openalex_topic'}),(:RicgraphNode {_key:'t999999992|openalex_topic'})",
        database_="neo4j",
    )
    with pytest.raises(GraphError):
        graph.replace_topics(
            record(doi), result(("https://openalex.org/T999999992",), "new"), old
        )
    assert graph.get_state(doi) == old


def test_publication_removed_mid_transaction_cannot_be_reported_as_saved(
    store, monkeypatch
):
    from ricgraph_topics.graph import MissingPublication

    graph, doi = store
    original = graph._publication

    def concurrent_harvest(tx, value):
        props = original(tx, value)
        graph.query(
            "MATCH(d:RicgraphNode {_key:$key}) DETACH DELETE d", key=doi + "|doi"
        )
        return props

    monkeypatch.setattr(graph, "_publication", concurrent_harvest)
    with pytest.raises(MissingPublication):
        graph.replace_topics(record(doi), result(), None)
    assert (
        graph.query(
            "MATCH(t:RicgraphTopicsTopic {_rt_topic_id:$id}) RETURN count(t) AS count",
            id="https://openalex.org/T999999991",
        )[0]["count"]
        == 0
    )


def test_source_provenance_saved_and_lower_priority_rejected_atomically(store):
    from ricgraph_topics.models import AbstractRecord
    from ricgraph_topics.graph import GraphError

    graph, doi = store
    pure = AbstractRecord(doi, "journal article", "Pure text", source="pure")
    graph.replace_topics(pure, result(), None)
    state = graph.get_state(doi)
    assert state.source == "pure"
    with pytest.raises(GraphError, match="source"):
        graph.replace_topics(record(doi), result(fp="oa"), state)
    assert graph.get_state(doi) == state
