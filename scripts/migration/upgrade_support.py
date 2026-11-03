"""Pure, conservative transformations for the Ricgraph 3.1 -> 3.5 migration."""
from copy import deepcopy
import hashlib
import json

RENAMES = {'OPENALEX': 'OPENALEX_ID_PERS', 'PURE_UUID_PERS': 'PURE_ID_PERS',
           'PURE_UUID_ORG': 'PURE_ID_ORG', 'PURE_UUID_RESOUT': 'PURE_ID_RESOUT'}
MODULUS = 2 ** 256


def upgrade_node(labels, properties, category_labels):
    props = deepcopy(properties)
    labels = set(labels)
    if 'RicgraphNode' not in labels:
        return sorted(labels), props
    if props.get('name') in RENAMES:
        props['name'] = RENAMES[props['name']]
        props['_key'] = props['value'].replace('|', '_').lower() + '|' + props['name'].lower()
    for field in ('url_main', 'url_other', 'url_asset'):
        value = props.get(field)
        if value is None or value == '' or value == 'unknown':
            props[field] = []
        elif isinstance(value, str):
            props[field] = [value]
        elif isinstance(value, list) and all(isinstance(x, str) for x in value):
            pass
        else:
            raise ValueError(f'Unsupported {field} type; refusing lossy conversion')
    for field in ('comment', 'year', 'license', 'access', 'source_event', 'history_event'):
        if props.get(field) is None or props[field] == '':
            props[field] = 'unknown'
    labels.update(category_labels.get(props.get('category'), []))
    if props.get('name') == 'person-root':
        labels.add('RicgraphPersonRoot')
    return sorted(labels), props


def canonical(value):
    if isinstance(value, dict):
        return ('dict', tuple((key, canonical(item)) for key, item in sorted(value.items())))
    if isinstance(value, (list, tuple)) and type(value) in (list, tuple):
        return ('sequence', tuple(canonical(item) for item in value))
    if isinstance(value, float):
        return ('float', value.hex())
    if isinstance(value, bytes):
        return ('bytes', value.hex())
    if type(value) in (str, int, bool, type(None)):
        return (type(value).__name__, value)
    return (type(value).__module__, type(value).__name__, str(value))


def record_hash(record):
    encoded = json.dumps(canonical(record), ensure_ascii=True, separators=(',', ':')).encode()
    return int.from_bytes(hashlib.sha256(encoded).digest(), 'big')


def quoted_identifier(value):
    return '`' + value.replace('`', '``') + '`'


def write_node_batch(driver, batch, labels, database='neo4j'):
    """Lock, compare and replace atomically; roll back the whole batch on drift."""
    if not batch:
        return
    lock = '_ricgraph_upgrade_lock'
    for row in batch:
        if lock in row['before'] or lock in row['props']:
            raise ValueError('Reserved upgrade lock property already exists')
    label_clause = ':'.join(quoted_identifier(x) for x in labels)
    query = (f'UNWIND $batch AS r MATCH(n) WHERE elementId(n)=r.id '
             f'SET n.{lock}=true '
             f'WITH n,r,properties(n) AS actual '
             'WHERE size(keys(actual))=size(keys(r.before))+1 '
             'AND all(key IN keys(r.before) WHERE actual[key]=r.before[key]) '
             'AND size(labels(n))=size(r.labels) '
             'AND all(label IN labels(n) WHERE label IN r.labels) '
             f'SET n=r.props SET n:{label_clause} RETURN count(n) AS matched')

    def apply(tx):
        matched = tx.run(query, batch=batch).single()['matched']
        if matched != len(batch):
            raise RuntimeError('A node changed concurrently; entire batch rolled back')

    with driver.session(database=database) as session:
        session.execute_write(apply)
