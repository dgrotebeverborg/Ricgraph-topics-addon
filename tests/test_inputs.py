import csv
import json
from pathlib import Path

import pytest


def csv_file(tmp_path, rows, name='abstracts.csv'):
    path = tmp_path / name
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        writer.writerow(['NAME', 'CATEGORY', 'VALUE', 'ABSTRACT'])
        writer.writerows(rows)
    return path


def test_normalizes_doi_and_multiline_utf8_and_merges_duplicates(tmp_path):
    from ricgraph_topics.inputs import read_abstract_csv
    path = csv_file(tmp_path, [
        ['DOI', 'journal article', ' https://doi.org/10.1234/ABC ', 'Café, "licht"\n en  water.'],
        ['DOI', 'journal article', 'doi:10.1234/abc', 'Café, "licht" en water.'],
    ])
    batch = read_abstract_csv(path)
    assert [(r.doi, r.category, r.abstract) for r in batch.records] == [
        ('10.1234/abc', 'journal article', 'Café, "licht" en water.')]
    assert (batch.rows_read, batch.duplicates, len(batch.issues)) == (2, 1, 0)


@pytest.mark.parametrize('value,expected', [
    ('HTTP://DX.DOI.ORG/10.1234/Ab%2Fc', '10.1234/ab/c'),
    ('10.1234/a(b);c', '10.1234/a(b);c'),
])
def test_doi_url_encoding_and_suffix_punctuation(tmp_path, value, expected):
    from ricgraph_topics.inputs import read_abstract_csv
    batch = read_abstract_csv(csv_file(tmp_path, [['DOI', 'article', value, 'text']]))
    assert batch.records[0].doi == expected


def test_invalid_rows_report_reason_without_leaking_abstract(tmp_path):
    from ricgraph_topics.inputs import read_abstract_csv
    path = csv_file(tmp_path, [
        ['DOI', 'article', '', 'sensitive text'],
        ['DOI', 'article', '10.1234/a', '  '],
        ['DOI', 'article', 'https://example.com/10.1234/a', 'sensitive text'],
        ['ORCID', 'person', '0000-0000', 'sensitive text'],
        ['DOI', '', '10.1234/b', 'sensitive text'],
    ])
    batch = read_abstract_csv(path)
    assert not batch.records
    assert batch.rows_read == 5
    assert [i.reason for i in batch.issues] == [
        'missing_doi', 'missing_abstract', 'invalid_doi', 'unsupported_name', 'missing_category']
    assert [i.row for i in batch.issues] == [2, 3, 4, 5, 6]
    assert 'sensitive text' not in repr(batch.issues)


@pytest.mark.parametrize('second', [
    ['DOI', 'article', '10.1234/a', 'different secret'],
    ['DOI', 'book', '10.1234/a', 'original secret'],
])
def test_conflicting_doi_aborts_whole_batch(tmp_path, second):
    from ricgraph_topics.inputs import InputError, read_abstract_csv
    path = csv_file(tmp_path, [['DOI', 'article', '10.1234/a', 'original secret'], second])
    with pytest.raises(InputError, match='conflict') as exc:
        read_abstract_csv(path)
    assert 'secret' not in str(exc.value)
    assert '10.1234/a' in str(exc.value)


@pytest.mark.parametrize('content', [
    'NAME,VALUE,ABSTRACT\nDOI,10.1234/a,text\n',
    'NAME,CATEGORY,VALUE,ABSTRACT,ABSTRACT\n',
    'NAME,CATEGORY,VALUE,ABSTRACT\nDOI,article,10.1234/a\n',
    'NAME,CATEGORY,VALUE,ABSTRACT\nDOI,article,10.1234/a,text,extra\n',
    'NAME,CATEGORY,VALUE,ABSTRACT\nDOI,article,10.1234/a,"unfinished\n',
    '',
])
def test_malformed_csv_is_rejected(tmp_path, content):
    from ricgraph_topics.inputs import InputError, read_abstract_csv
    path = tmp_path / 'broken.csv'
    path.write_text(content)
    with pytest.raises(InputError):
        read_abstract_csv(path)


def test_manifest_resolves_paths_and_detects_cross_file_conflicts(tmp_path, monkeypatch):
    from ricgraph_topics.inputs import InputError, read_manifest
    csv_file(tmp_path, [['DOI', 'article', '10.1234/a', 'first']], 'one.csv')
    csv_file(tmp_path, [['DOI', 'article', '10.1234/a', 'second']], 'two.csv')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'source': 'openalex', 'files': ['one.csv', 'two.csv']}))
    monkeypatch.chdir(tmp_path.parent)
    with pytest.raises(InputError, match='conflict'):
        read_manifest(manifest)


def test_empty_manifest_does_not_read_old_csv(tmp_path):
    from ricgraph_topics.inputs import read_manifest
    (tmp_path / 'openalex_abstracts.csv').write_text('stale malformed input')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text('{"source":"openalex","files":[]}')
    batch = read_manifest(manifest)
    assert not batch.records and batch.rows_read == 0


@pytest.mark.parametrize('manifest', [
    {'source': 'pure', 'files': ['missing.csv']},
    {'source': 'openalex', 'files': 'missing.csv'},
    {'source': 'openalex', 'files': [42]},
    {'source': 'openalex', 'files': ['']},
    {'source': 'openalex', 'files': ['bad\0.csv']},
    {'source': 'openalex', 'file': []},
    [],
])
def test_invalid_manifest_is_rejected_before_reading_files(tmp_path, manifest):
    from ricgraph_topics.inputs import InputError, read_manifest
    path = tmp_path / 'manifest.json'
    path.write_text(json.dumps(manifest))
    with pytest.raises(InputError, match='manifest|source'):
        read_manifest(path)


def test_malformed_doi_url_is_reported_as_invalid_row(tmp_path):
    from ricgraph_topics.inputs import read_abstract_csv
    batch = read_abstract_csv(csv_file(tmp_path, [['DOI', 'article', 'https://[bad/10.1234/a', 'text']]))
    assert not batch.records
    assert batch.issues[0].reason == 'invalid_doi'


def test_manifest_valid_files_merge_identical_dois(tmp_path):
    from ricgraph_topics.inputs import read_manifest
    for name in ['one.csv', 'two.csv']:
        csv_file(tmp_path, [['DOI', 'article', '10.1234/a', 'same text']], name)
    path = tmp_path / 'manifest.json'
    path.write_text('{"source":"openalex","files":["one.csv","two.csv"]}')
    batch = read_manifest(path)
    assert len(batch.records) == 1 and batch.duplicates == 1 and batch.rows_read == 2
