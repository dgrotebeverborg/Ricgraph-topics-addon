"""Migration inventory must expose risks without claiming an upgrade succeeded."""
import importlib.util
from pathlib import Path

import pytest


def load_audit():
    path = Path(__file__).resolve().parents[1] / 'scripts/migration/audit_ricgraph.py'
    assert path.is_file(), 'The read-only migration audit has not been implemented'
    spec = importlib.util.spec_from_file_location('migration_audit', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def result(columns, rows):
    return {'columns': columns, 'data': [{'row': row} for row in rows]}


def snapshot():
    return {'errors': [], 'results': [
        result(['nodes'], [[12]]),
        result(['directed_relationships'], [[20]]),
        result(['name', 'versions', 'edition'], [['Neo4j Kernel', ['5.27.0'], 'community']]),
        result(['name', 'count'], [['DOI', 3], ['PURE_UUID_PERS', 2], ['OPENALEX_TOPIC', 1]]),
        result(['labels', 'count'], [[['RicgraphNode'], 10], [['SciGraph', 'Topic'], 2]]),
        result(['type', 'count'], [['LINKS_TO', 18], ['HAS_TOPIC', 2]]),
        result(['url_main_type', 'url_other_type', 'count'], [['STRING NOT NULL', 'STRING NOT NULL', 10]]),
        result(['duplicate_key_groups', 'duplicate_key_nodes'], [[0, None]]),
        result(['missing_keys'], [[0]]),
        result(['old_name', 'new_name', 'conflicts'], []),
    ]}


def test_inventory_preserves_extension_counts_and_identifies_conversion_work():
    report = load_audit().build_report([snapshot()])
    assert report['counts'] == {'nodes': 12, 'relationships': 20, 'ricgraph_nodes': 10,
                                'other_nodes': 2, 'doi_nodes': 3, 'existing_openalex_topics': 1}
    assert report['rename_candidates'] == {'PURE_UUID_PERS': {'new_name': 'PURE_ID_PERS', 'count': 2}}
    assert report['url_shapes'][0]['count'] == 10
    assert report['relationship_counts']['HAS_TOPIC'] == 2
    assert report['backup_verified'] is False
    assert report['ready_for_upgrade'] is False


def test_database_errors_refuse_partial_success():
    partial = snapshot()
    partial['errors'] = [{'code': 'Neo.ClientError.Statement.SyntaxError', 'message': 'private diagnostic'}]
    with pytest.raises(ValueError, match='Neo.ClientError.Statement.SyntaxError') as e:
        load_audit().build_report([partial])
    assert 'private diagnostic' not in str(e.value)


def test_missing_inventory_cannot_look_like_empty_database():
    with pytest.raises(ValueError, match='Missing required inventory'):
        load_audit().build_report([{'errors': [], 'results': []}])


def test_key_conflicts_are_reported_as_blockers():
    data = snapshot()
    data['results'][-1] = result(['old_name', 'new_name', 'conflicts'], [['PURE_UUID_PERS', 'PURE_ID_PERS', 2]])
    data['results'][-3] = result(['duplicate_key_groups', 'duplicate_key_nodes'], [[1, 3]])
    report = load_audit().build_report([data])
    assert report['key_checks']['duplicate_key_nodes'] == 3
    assert report['key_checks']['rename_conflicts'][0]['conflicts'] == 2
    assert any('key' in item.lower() for item in report['blockers'])


def test_config_comparison_preserves_custom_fields_without_reporting_credentials(tmp_path):
    old = tmp_path / 'old.ini'
    new = tmp_path / 'new.ini'
    old.write_text('[Ricgraph]\nricgraph_properties_additional=comment,openalex_domain_id\n'
                   '[GraphDB]\ngraphdb_password=do-not-report-this\n')
    new.write_text('[Ricgraph]\nricgraph_properties_additional=comment,license,url_asset\n')
    report = load_audit().compare_config_fields(old, new)
    assert report['preserve_custom_fields'] == ['openalex_domain_id']
    assert report['new_fields'] == ['license', 'url_asset']
    assert 'do-not-report-this' not in str(report)


def test_inconsistent_node_totals_reject_mixed_snapshots():
    data = snapshot()
    data['results'][0] = result(['nodes'], [[8]])
    with pytest.raises(ValueError, match='Node counts disagree'):
        load_audit().build_report([data])
