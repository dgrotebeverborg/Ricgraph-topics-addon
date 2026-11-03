"""Run explicitly against the disposable migration database, never production."""
import importlib.util
import json
import os
from pathlib import Path

import pytest


@pytest.fixture
def database():
    if os.environ.get('RICGRAPH_TEST_MIGRATION_DB') != '1':
        pytest.skip('Requires explicit disposable test database opt-in')
    from neo4j import GraphDatabase
    root = Path(__file__).resolve().parents[1]
    settings = json.loads((root / '.runtime/test-db.json').read_text())
    assert settings['uri'] == 'bolt://127.0.0.1:7695'
    with GraphDatabase.driver(settings['uri'], auth=(settings['user'], settings['password'])) as d:
        yield d
        d.execute_query('MATCH (n:_UpgradeBatchTest) DETACH DELETE n', database_='neo4j')


def module():
    path = Path(__file__).resolve().parents[1] / 'scripts/migration/upgrade_support.py'
    spec = importlib.util.spec_from_file_location('upgrade_support', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_concurrent_property_change_rolls_back_entire_batch(database):
    m = module()
    result = database.execute_query('CREATE (a:_UpgradeBatchTest {v:1}), (b:_UpgradeBatchTest {v:2}) '
                                    'RETURN elementId(a) AS a, elementId(b) AS b', database_='neo4j')[0][0]
    batch = [{'id': result['a'], 'before': {'v': 1}, 'labels': ['_UpgradeBatchTest'], 'props': {'v': 11}},
             {'id': result['b'], 'before': {'v': 1}, 'labels': ['_UpgradeBatchTest'], 'props': {'v': 12}}]
    with pytest.raises(RuntimeError, match='changed concurrently'):
        m.write_node_batch(database, batch, ['_UpgradeBatchTest'])
    values = database.execute_query('MATCH (n:_UpgradeBatchTest) RETURN properties(n) AS p ORDER BY n.v', database_='neo4j')[0]
    assert [dict(row['p']) for row in values] == [{'v': 1}, {'v': 2}]


def test_matching_batch_updates_values_without_leaving_lock_property(database):
    m = module()
    result = database.execute_query('CREATE (n:_UpgradeBatchTest {v:1}) RETURN elementId(n) AS id', database_='neo4j')[0][0]
    m.write_node_batch(database, [{'id': result['id'], 'before': {'v': 1}, 'labels': ['_UpgradeBatchTest'],
                                 'props': {'v': 2, 'extra': ['kept']}}], ['_UpgradeBatchTest'])
    props = database.execute_query('MATCH (n:_UpgradeBatchTest) RETURN properties(n) AS p', database_='neo4j')[0][0]['p']
    assert dict(props) == {'v': 2, 'extra': ['kept']}
