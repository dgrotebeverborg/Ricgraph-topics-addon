import importlib.util
from pathlib import Path

import pytest


def support():
    path = Path(__file__).resolve().parents[1] / 'scripts/migration/upgrade_support.py'
    assert path.exists(), 'Upgrade support is not implemented'
    spec = importlib.util.spec_from_file_location('upgrade_support', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_conversion_preserves_custom_data_and_is_idempotent():
    mod = support()
    original = {'name': 'PURE_UUID_PERS', 'value': 'ABC', '_key': 'abc|pure_uuid_pers',
                'category': 'person', 'url_main': 'https://example.org/a', 'url_other': '',
                '_history': ['harvested'], '_source': ['Pure-UU'], 'custom': ['keep', 'me']}
    labels, props = mod.upgrade_node(['RicgraphNode'], original, {'person': ['RicgraphPerson']})
    assert props['name'] == 'PURE_ID_PERS'
    assert props['_key'] == 'abc|pure_id_pers'
    assert props['url_main'] == ['https://example.org/a']
    assert props['url_other'] == [] and props['url_asset'] == []
    assert props['license'] == props['access'] == 'unknown'
    assert props['custom'] == ['keep', 'me'] and props['_history'] == ['harvested']
    assert labels == ['RicgraphNode', 'RicgraphPerson']
    assert original['name'] == 'PURE_UUID_PERS'
    assert mod.upgrade_node(labels, props, {'person': ['RicgraphPerson']}) == (labels, props)


def test_non_ricgraph_data_stays_exactly_the_same():
    original = {'name': 'PURE_UUID_PERS', 'url_main': 'preserve this string', 'claim': 'test'}
    assert support().upgrade_node(['SciGraph', 'Claim'], original, {}) == (['Claim', 'SciGraph'], original)


def test_personroot_receives_both_required_labels():
    labels, _ = support().upgrade_node(['RicgraphNode'],
        {'name': 'person-root', 'value': 'x', 'category': 'person', '_key': 'x|person-root'},
        {'person': ['RicgraphPerson']})
    assert labels == ['RicgraphNode', 'RicgraphPerson', 'RicgraphPersonRoot']


def test_invalid_urls_fail_before_any_silent_conversion():
    with pytest.raises(ValueError, match='url_main'):
        support().upgrade_node(['RicgraphNode'],
            {'name': 'DOI', 'value': 'x', 'category': 'article', 'url_main': 123}, {})


def test_multiset_digest_is_order_independent_but_catches_property_loss():
    mod = support()
    first = (1, ['RicgraphNode'], {'x': 2, 'y': ['a', 'b']})
    same = (1, ['RicgraphNode'], {'y': ['a', 'b'], 'x': 2})
    different = (1, ['RicgraphNode'], {'x': 2})
    assert mod.record_hash(first) == mod.record_hash(same)
    assert mod.record_hash(first) != mod.record_hash(different)


def test_identifier_key_escapes_separator_and_lowercases():
    _, props = support().upgrade_node(['RicgraphNode'],
        {'name': 'OPENALEX', 'value': 'A|BC', 'category': 'person'}, {})
    assert props['_key'] == 'a_bc|openalex_id_pers'


def test_fingerprint_ignores_python_object_sharing():
    first = ''.join(['a long repeated string', ' with some content'])
    equal = ''.join(['a long repeated string', ' with some content'])
    assert first == equal and first is not equal
    assert support().record_hash([first, first]) == support().record_hash([first, equal])
