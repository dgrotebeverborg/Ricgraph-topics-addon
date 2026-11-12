import pytest
from ricgraph_topics.graph import GraphStore, GraphError


class ReadTransaction:
    def run(self, query, **parameters):
        assert parameters['name'] == 'PURE_ID_RESOUT'
        assert parameters['key'] == 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa|pure_id_resout'
        return [{'d': {'category':'data set', 'value':'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'}}]


def test_generic_lookup_validates_exact_category():
    graph = GraphStore(None)
    props = graph._target(ReadTransaction(), 'PURE_ID_RESOUT', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'data set')
    assert props['category'] == 'data set'
    with pytest.raises(GraphError, match='category'):
        graph._target(ReadTransaction(), 'PURE_ID_RESOUT', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'software')
