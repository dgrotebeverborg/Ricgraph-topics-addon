from types import SimpleNamespace
import uuid
import pytest


@pytest.fixture
def generic(store):
    graph, _ = store
    value = str(uuid.uuid4())
    rec = SimpleNamespace(name='PURE_ID_RESOUT', value=value, category='data set', source='pure')
    graph.query('CREATE(:RicgraphNode {_key:$key,name:$name,value:$value,category:$category,comment:"Dataset"})', key=value+'|pure_id_resout', name=rec.name, value=value, category=rec.category)
    try:
        yield graph, rec
    finally:
        graph.query('MATCH(n:RicgraphNode {_key:$key}) DETACH DELETE n', key=value+'|pure_id_resout')


def outcome(date, fp='first', ids=('https://openalex.org/T999999991',)):
    return SimpleNamespace(topic_ids=ids, fingerprint=fp, method='test', model_digest='model', artifact_created_at=date, artifact_digest=fp)


def test_generic_target_category_and_artifact_order_are_transactional(generic):
    from ricgraph_topics.graph import GraphError, StaleState
    graph, rec = generic
    graph.replace_topics(rec, outcome('2026-11-12T12:00:00Z'), None)
    state = graph.get_state(rec.value, rec.name)
    assert state.materialized and state.artifact_created_at == '2026-11-12T12:00:00Z'
    assert state.artifact_digest == 'first'
    with pytest.raises(StaleState):
        graph.replace_topics(rec, outcome('2026-11-11T12:00:00Z', 'older', ()), state)
    assert graph.get_state(rec.value, rec.name) == state
    rec.category = 'software'
    with pytest.raises(GraphError, match='category'):
        graph.replace_topics(rec, outcome('2026-11-13T12:00:00Z'), state)
    assert graph.get_state(rec.value, rec.name) == state


def test_generic_explorer_and_legacy_date_preservation(generic):
    from ricgraph_topics.explorer.queries import GraphQueries
    graph, rec = generic
    graph.replace_topics(rec, outcome('2026-11-12T12:00:00Z'), None)
    state = graph.get_state(rec.value, rec.name)
    graph.replace_topics(rec, outcome('', 'legacy'), state)
    assert graph.get_state(rec.value, rec.name).artifact_created_at == state.artifact_created_at
    queries = GraphQueries(graph)
    rows, _ = queries.publications(['https://openalex.org/T999999991'])
    assert any(r['name'] == rec.name and r['value'] == rec.value and r['category'] == rec.category for r in rows)
    assert queries.item(rec.name, rec.value)['title'] == 'Dataset'
    assert queries.search_topics('first')


def test_generic_repeat_clear_preserves_foreign_links_and_priority(generic):
    from ricgraph_topics.graph import GraphError, StaleState
    graph, rec = generic
    key = rec.value + '|pure_id_resout'
    graph.replace_topics(rec, outcome('2026-11-12T12:00:00Z'), None)
    old = graph.get_state(rec.value, rec.name)
    graph.query('MATCH(d:RicgraphNode {_key:$key})-[:LINKS_TO]->(t:RicgraphTopicsTopic) CREATE(d)-[:LINKS_TO {foreign:true}]->(t)', key=key)
    graph.replace_topics(rec, outcome('2026-11-12T12:00:00Z'), old)
    current = graph.get_state(rec.value, rec.name)
    assert current.materialized and current.topic_ids == old.topic_ids
    with pytest.raises(StaleState):
        graph.replace_topics(rec, outcome('2026-11-13T12:00:00Z'), old)
    rec.source = 'openalex'
    with pytest.raises(GraphError, match='source'):
        graph.replace_topics(rec, outcome('2026-11-13T12:00:00Z'), current)
    rec.source = 'pure'
    graph.replace_topics(rec, outcome('2026-11-13T12:00:00Z', 'empty', ()), current)
    assert graph.get_state(rec.value, rec.name).topic_ids == ()
    assert graph.query('MATCH(d:RicgraphNode {_key:$key})-[r:LINKS_TO {foreign:true}]->() RETURN count(r) AS n', key=key)[0]['n'] == 1


def test_press_media_identity_and_cursor_pagination(generic):
    from ricgraph_topics.explorer.queries import GraphQueries
    graph, rec = generic
    value = str(uuid.uuid4())
    key = value + '|pure_id_press_media'
    press = SimpleNamespace(name='PURE_ID_PRESS_MEDIA', value=value, category='press / media', source='pure')
    graph.query('CREATE(:RicgraphNode {_key:$key,name:$name,value:$value,category:$category})', key=key, name=press.name, value=value, category=press.category)
    try:
        for target in (rec, press):
            graph.validate_target(target.value, target.name, target.category)
            graph.replace_topics(target, outcome('2026-11-12T12:00:00Z'), None)
        queries = GraphQueries(graph)
        page, cursor = queries.publications(['https://openalex.org/T999999991'], limit=1)
        following, last = queries.publications(['https://openalex.org/T999999991'], after=cursor, limit=1)
        assert {r['name'] for r in page + following} == {'PURE_ID_RESOUT', 'PURE_ID_PRESS_MEDIA'}
        assert last is None
        assert queries.item(press.name, value)['category'] == 'press / media'
    finally:
        graph.query('MATCH(n:RicgraphNode {_key:$key}) DETACH DELETE n', key=key)


def test_colliding_ricgraph_doi_keys_do_not_match_another_value(store):
    from ricgraph_topics.graph import GraphError
    import pytest
    graph, doi = store
    stored = doi + '_suffix'
    requested = doi + '|suffix'
    key = stored + '|doi'
    graph.query("CREATE(n:RicgraphNode {_key:$key,name:'DOI',value:$value,category:'journal article'})",key=key,value=stored)
    try:
        with pytest.raises(GraphError, match='value'):
            graph.validate_target(requested)
        from ricgraph_topics.explorer.queries import GraphQueries
        assert GraphQueries(graph).item('DOI', requested) is None
        assert GraphQueries(graph).publication(requested) is None
    finally:
        graph.query('MATCH(n:RicgraphNode {_key:$key}) DETACH DELETE n',key=key)
