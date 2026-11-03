#!/usr/bin/env python3
"""Summarize read-only Neo4j HTTP inventory responses; never mutate the graph.

This audit is not a backup or a compatibility certificate. Run the printed
query payload against the source database, then pass the response to --responses.
Credentials are deliberately outside this tool's request/report interfaces.
"""
import argparse
import configparser
import json
from pathlib import Path


RENAMES = {
    'OPENALEX': 'OPENALEX_ID_PERS',
    'PURE_UUID_PERS': 'PURE_ID_PERS',
    'PURE_UUID_ORG': 'PURE_ID_ORG',
    'PURE_UUID_RESOUT': 'PURE_ID_RESOUT',
}

QUERIES = [
    'CALL dbms.components() YIELD name,versions,edition RETURN name,versions,edition',
    'MATCH (n) RETURN count(n) AS nodes',
    'MATCH ()-[r]->() RETURN count(r) AS directed_relationships',
    'MATCH (n:RicgraphNode) RETURN n.name AS name,count(*) AS count ORDER BY count DESC',
    'MATCH (n) RETURN labels(n) AS labels,count(*) AS count ORDER BY count DESC',
    'MATCH ()-[r]->() RETURN type(r) AS type,count(*) AS count ORDER BY count DESC',
    'SHOW CONSTRAINTS',
    'SHOW INDEXES',
    'CALL db.info()',
    'MATCH (n:RicgraphNode) RETURN valueType(n.url_main) AS url_main_type,'
    'valueType(n.url_other) AS url_other_type,count(*) AS count',
    'MATCH (n:RicgraphNode) RETURN count(n.license) AS license,'
    'count(n.access) AS access,count(n.url_asset) AS url_asset,count(n.embedding) AS embedding',
    'MATCH (n:RicgraphNode) WITH n._key AS key,count(*) AS occurrences '
    'WHERE key IS NOT NULL AND occurrences>1 RETURN count(*) AS duplicate_key_groups,'
    'sum(occurrences-1) AS duplicate_key_nodes',
    'MATCH (n:RicgraphNode) WHERE n._key IS NULL RETURN count(*) AS missing_keys',
    'UNWIND $renames AS mapping MATCH (n:RicgraphNode {name:mapping.old}) '
    'MATCH (m:RicgraphNode {name:mapping.new,value:n.value}) '
    'RETURN mapping.old AS old_name,mapping.new AS new_name,count(*) AS conflicts',
]


def query_payload():
    """Return fixed read-only queries; no interpolated input or credentials."""
    renames = [{'old': old, 'new': new} for old, new in RENAMES.items()]
    return {'statements': [{'statement': q, 'parameters': {'renames': renames}}
                           for q in QUERIES]}


def build_report(responses):
    tables = {}
    for response in responses:
        if response.get('errors'):
            codes = ', '.join(e.get('code', 'unknown') for e in response['errors'])
            raise ValueError('Database inventory failed: ' + codes)
        for result in response.get('results', []):
            columns = tuple(result['columns'])
            rows = [dict(zip(columns, item['row'], strict=True)) for item in result['data']]
            tables[columns] = rows
    required = [('nodes',), ('directed_relationships',), ('labels', 'count'), ('name', 'count')]
    if any(key not in tables for key in required):
        raise ValueError('Missing required inventory: counts, labels or Ricgraph names')
    nodes = tables[('nodes',)][0]['nodes']
    relationships = tables[('directed_relationships',)][0]['directed_relationships']
    label_rows = tables[('labels', 'count')]
    if sum(row['count'] for row in label_rows) != nodes:
        raise ValueError('Node counts disagree; repeat the inventory during a quiet period')
    ricgraph_nodes = sum(r['count'] for r in label_rows if 'RicgraphNode' in r['labels'])
    names = {row['name']: row['count'] for row in tables[('name', 'count')]}
    duplicates = tables.get(('duplicate_key_groups', 'duplicate_key_nodes'), [])
    missing = tables.get(('missing_keys',), [])
    conflicts = tables.get(('old_name', 'new_name', 'conflicts'))
    blockers = ['A consistent backup and verified restore are required before migration.',
                'Ricgraph 3.5 compatibility must be tested on a restored copy first.']
    if not duplicates or not missing or conflicts is None:
        blockers.append('Key checks are incomplete.')
    if duplicates and duplicates[0]['duplicate_key_groups']:
        blockers.append('Duplicate keys require explicit resolution before migration.')
    if missing and missing[0]['missing_keys']:
        blockers.append('Missing keys require explicit resolution before migration.')
    if conflicts:
        blockers.append('Identifier rename key conflicts require explicit resolution.')
    schema = []
    for cols, rows in tables.items():
        if 'entityType' in cols and 'name' in cols:
            schema.extend({k: row[k] for k in ('name', 'type', 'entityType', 'labelsOrTypes', 'properties')
                           if k in row} for row in rows)
    return {
        'read_only': True, 'backup_verified': False, 'ready_for_upgrade': False,
        'server': tables.get(('name', 'versions', 'edition'), []),
        'database_identity': tables.get(('id', 'name', 'creationDate'), []),
        'counts': {'nodes': nodes, 'relationships': relationships, 'ricgraph_nodes': ricgraph_nodes,
                   'other_nodes': nodes - ricgraph_nodes, 'doi_nodes': names.get('DOI', 0),
                   'existing_openalex_topics': names.get('OPENALEX_TOPIC', 0)},
        'name_counts': names, 'label_counts': label_rows,
        'relationship_counts': {r['type']: r['count'] for r in tables.get(('type', 'count'), [])},
        'rename_candidates': {old: {'new_name': new, 'count': names[old]}
                              for old, new in RENAMES.items() if names.get(old)},
        'url_shapes': tables.get(('url_main_type', 'url_other_type', 'count'), []),
        'new_property_counts': tables.get(('license', 'access', 'url_asset', 'embedding'), []),
        'key_checks': {'duplicate_key_groups': duplicates[0]['duplicate_key_groups'] if duplicates else None,
                       'duplicate_key_nodes': (duplicates[0]['duplicate_key_nodes'] or 0) if duplicates else None,
                       'missing_keys': missing[0]['missing_keys'] if missing else None,
                       'rename_conflicts': conflicts},
        'schema': schema, 'blockers': blockers,
    }


def compare_config_fields(old_path, new_path):
    def read_fields(path):
        config = configparser.ConfigParser(interpolation=None)
        with Path(path).open() as source:
            config.read_file(source)
        value = config.get('Ricgraph', 'ricgraph_properties_additional')
        return {field.strip() for field in value.split(',') if field.strip()}
    old, new = read_fields(old_path), read_fields(new_path)
    return {'preserve_custom_fields': sorted(old - new), 'new_fields': sorted(new - old)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--print-request', action='store_true')
    parser.add_argument('--responses', nargs='+', type=Path)
    parser.add_argument('--old-config', type=Path)
    parser.add_argument('--new-config', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.print_request:
        report = query_payload()
    else:
        if not args.responses:
            parser.error('--responses or --print-request is required')
        if bool(args.old_config) != bool(args.new_config):
            parser.error('--old-config and --new-config must be supplied together')
        try:
            report = build_report([json.loads(p.read_text()) for p in args.responses])
            if args.old_config:
                report['configuration'] = compare_config_fields(args.old_config, args.new_config)
        except (ValueError, KeyError, IndexError, OSError, configparser.Error) as exc:
            parser.exit(2, f'Inventory could not be completed: {type(exc).__name__}: {exc}\n')
    output = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.write_text(output)
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
