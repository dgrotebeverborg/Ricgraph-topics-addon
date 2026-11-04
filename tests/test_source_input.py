import json
import pytest
from test_inputs import csv_file
from ricgraph_topics.inputs import read_manifest, InputError


def manifest(tmp_path, groups):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"sources": groups}))
    return path


def group(source, *files):
    return {"source": source, "files": list(files)}


@pytest.mark.parametrize("reverse", [False, True])
def test_pure_wins_independent_of_manifest_order_and_empty_pure_falls_back(
    tmp_path, reverse
):
    csv_file(
        tmp_path,
        [
            ["DOI", "article", "10.1234/a", "<p>Pure &amp; text</p><p>Next</p>"],
            ["DOI", "article", "10.1234/b", "<p> </p>"],
        ],
        "pure.csv",
    )
    csv_file(
        tmp_path,
        [
            ["DOI", "article", "10.1234/a", "Other"],
            ["DOI", "article", "10.1234/b", "Fallback"],
        ],
        "oa.csv",
    )
    groups = [group("pure", "pure.csv"), group("openalex", "oa.csv")]
    batch = read_manifest(manifest(tmp_path, groups[::-1] if reverse else groups))
    records = {r.doi: r for r in batch.records}
    assert records["10.1234/a"].abstract == "Pure & text Next"
    assert records["10.1234/a"].source == "pure"
    assert records["10.1234/b"].source == "openalex"
    assert batch.rows_read == 4 and batch.superseded == 1
    assert [i.reason for i in batch.issues] == ["missing_abstract"]
    assert set(batch.input_paths) == {tmp_path / "pure.csv", tmp_path / "oa.csv"}


def test_legacy_pure_manifest_records_source(tmp_path):
    csv_file(tmp_path, [["DOI", "article", "10.1234/a", "Text"]], "pure.csv")
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(group("pure", "pure.csv")))
    assert read_manifest(path).records[0].source == "pure"


def test_same_source_conflict_still_aborts_even_if_other_source_wins(tmp_path):
    csv_file(
        tmp_path,
        [
            ["DOI", "article", "10.1234/a", "First"],
            ["DOI", "article", "10.1234/a", "Second"],
        ],
        "oa.csv",
    )
    csv_file(tmp_path, [["DOI", "article", "10.1234/a", "Pure"]], "pure.csv")
    with pytest.raises(InputError, match="conflict"):
        read_manifest(
            manifest(tmp_path, [group("pure", "pure.csv"), group("openalex", "oa.csv")])
        )


@pytest.mark.parametrize(
    "groups",
    [
        [group("unknown")],
        [group("pure"), group("pure")],
        [group("pure", "same.csv"), group("openalex", "same.csv")],
        [{"source": "pure", "files": "bad"}],
        [group("pure", 42)],
        [{"source": "pure", "files": [], "extra": 1}],
        "bad",
    ],
)
def test_invalid_groups_rejected_before_opening_input(tmp_path, groups):
    with pytest.raises(InputError, match="manifest|source|duplicate"):
        read_manifest(manifest(tmp_path, groups))


def test_empty_groups_do_not_search_old_files(tmp_path):
    (tmp_path / "pure.csv").write_text("stale")
    assert not read_manifest(
        manifest(tmp_path, [group("pure"), group("openalex")])
    ).records


def test_explicit_skip_conflicts_excludes_entire_doi_even_from_other_source(tmp_path):
    csv_file(
        tmp_path,
        [
            ["DOI", "article", "10.1234/a", "One"],
            ["DOI", "article", "10.1234/a", "Two"],
            ["DOI", "article", "10.1234/b", "Good"],
        ],
        "pure.csv",
    )
    csv_file(
        tmp_path,
        [
            ["DOI", "article", "10.1234/a", "Fallback"],
            ["DOI", "article", "10.1234/c", "Other"],
        ],
        "oa.csv",
    )
    path = manifest(tmp_path, [group("pure", "pure.csv"), group("openalex", "oa.csv")])
    data = json.loads(path.read_text())
    data["conflicts"] = "skip"
    path.write_text(json.dumps(data))
    batch = read_manifest(path)
    assert {r.doi for r in batch.records} == {"10.1234/b", "10.1234/c"}
    assert batch.conflicted_dois == ("10.1234/a",)
    assert sum(i.reason == "conflicting_doi" for i in batch.issues) == 3


def test_unknown_conflict_policy_rejected(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        json.dumps({"source": "pure", "files": [], "conflicts": "choose-random"})
    )
    with pytest.raises(InputError, match="conflicts"):
        read_manifest(path)
