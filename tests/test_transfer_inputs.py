import csv
import json
import pytest


def manifest(tmp_path, rows, metadata=None, source="pure"):
    f = tmp_path / "abstracts.csv"
    with f.open("w") as s:
        w = csv.DictWriter(s, fieldnames=["NAME", "VALUE", "CATEGORY", "ABSTRACT"])
        w.writeheader()
        w.writerows(rows)
    m = tmp_path / "metadata.csv"
    with m.open("w") as s:
        w = csv.DictWriter(s, fieldnames=["NAME", "VALUE", "CATEGORY", "TITLE"])
        w.writeheader()
        w.writerows(metadata or [])
    p = tmp_path / "input.json"
    p.write_text(
        json.dumps(
            {
                "schema": "ricgraph-topics-input/v1",
                "sources": [
                    {"source": source, "files": [f.name], "metadata_files": [m.name]}
                ],
            }
        )
    )
    return p


def test_harvest_rows_join_metadata_and_keep_pure_id_title_only(tmp_path):
    from ricgraph_topics.transfer_inputs import read_transfer_manifest

    doi = {
        "NAME": "DOI",
        "VALUE": "https://doi.org/10.1234/ABC",
        "CATEGORY": "data set",
        "ABSTRACT": "<p>Useful data</p>",
    }
    uid = "12345678-1234-1234-1234-123456789012"
    p = manifest(
        tmp_path,
        [doi],
        [
            {
                "NAME": "DOI",
                "VALUE": "10.1234/abc",
                "CATEGORY": "data set",
                "TITLE": "Data",
            },
            {
                "NAME": "PURE_ID_RESOUT",
                "VALUE": uid,
                "CATEGORY": "software",
                "TITLE": "Software",
            },
        ],
    )
    batch = read_transfer_manifest(p)
    assert len(batch.records) == 2
    assert batch.records[0].value == "10.1234/abc"
    assert batch.records[0].abstract == "Useful data"
    assert batch.records[0].title == "Data"
    assert batch.records[1].abstract == ""
    assert batch.records[1].name == "PURE_ID_RESOUT"


def test_conflicting_abstracts_refused_before_classification(tmp_path):
    from ricgraph_topics.transfer_inputs import read_transfer_manifest

    row = {
        "NAME": "DOI",
        "VALUE": "10.1234/x",
        "CATEGORY": "journal article",
        "ABSTRACT": "First",
    }
    p = manifest(tmp_path, [row, dict(row, ABSTRACT="Different")])
    with pytest.raises(ValueError, match="conflict"):
        read_transfer_manifest(p)


def test_duplicate_author_metadata_rows_do_not_duplicate_items(tmp_path):
    from ricgraph_topics.transfer_inputs import read_transfer_manifest

    row = {
        "NAME": "DOI",
        "VALUE": "10.1234/x",
        "CATEGORY": "journal article",
        "TITLE": "Title",
    }
    p = manifest(tmp_path, [], [row, row])
    assert len(read_transfer_manifest(p).records) == 1


def test_unsupported_identity_is_rejected(tmp_path):
    from ricgraph_topics.transfer_inputs import read_transfer_manifest

    p = manifest(
        tmp_path,
        [
            {
                "NAME": "ORCID",
                "VALUE": "person",
                "CATEGORY": "person",
                "ABSTRACT": "Text",
            }
        ],
    )
    with pytest.raises(ValueError):
        read_transfer_manifest(p)


def test_pure_description_wins_but_title_only_does_not_hide_openalex_abstract(tmp_path):
    from ricgraph_topics.transfer_inputs import read_transfer_manifest
    pure_dir = tmp_path / 'pure'
    oa_dir = tmp_path / 'oa'
    pure_dir.mkdir()
    oa_dir.mkdir()
    metadata = {'NAME': 'DOI', 'VALUE': '10.1234/x', 'CATEGORY': 'journal article', 'TITLE': 'Title'}
    pure = manifest(pure_dir, [], [metadata])
    oa = manifest(oa_dir, [{'NAME': 'DOI', 'VALUE': '10.1234/x', 'CATEGORY': 'journal article', 'ABSTRACT': 'Detailed OA abstract'}], [metadata], source='openalex')
    groups = []
    for p in (pure, oa):
        group = json.loads(p.read_text())['sources'][0]
        for key in ('files', 'metadata_files'):
            group[key] = [str(p.parent / f) for f in group[key]]
        groups.append(group)
    combined = tmp_path / 'combined.json'
    combined.write_text(json.dumps({'schema': 'ricgraph-topics-input/v1', 'sources': groups}))
    row = read_transfer_manifest(combined).records[0]
    assert row.source == 'openalex' and row.abstract == 'Detailed OA abstract'
    manifest(pure_dir, [{'NAME': 'DOI', 'VALUE': '10.1234/x', 'CATEGORY': 'journal article', 'ABSTRACT': '<p>Pure abstract</p>'}], [metadata])
    row = read_transfer_manifest(combined).records[0]
    assert row.source == 'pure' and row.abstract == 'Pure abstract'
