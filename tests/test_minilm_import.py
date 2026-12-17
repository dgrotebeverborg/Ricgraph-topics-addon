from dataclasses import asdict
import json
from unittest.mock import Mock, patch

import pytest

from ricgraph_topics.catalog import fingerprint
from ricgraph_topics.graph import ProcessingState
from ricgraph_topics.minilm_import import import_minilm
from ricgraph_topics.transfer_inputs import InputRecord


def export(tmp_path):
    record = asdict(
        InputRecord("DOI", "10.1234/river", "journal article", "pure", "", "Water.")
    )
    pipeline = "a" * 64
    topic = {
        "id": "https://openalex.org/T12543",
        "name": "Groundwater and Watershed Analysis",
    }
    row = dict(
        record=record,
        classification=dict(
            method="original-fusion-v1",
            topic_ids=[topic["id"]],
            llm_matches=[],
            model_digest=None,
            evidence=[{"topic_id": topic["id"]}],
            fingerprint=fingerprint(dict(record=record, pipeline=pipeline)),
        ),
        topics=[topic],
    )
    (tmp_path / "method.json").write_text(
        json.dumps(
            dict(
                model="sentence-transformers/all-MiniLM-L6-v2",
                method="original-fusion-v1",
                llm=False,
                pipeline=pipeline,
            )
        )
    )
    (tmp_path / "progress.json").write_text(
        json.dumps(
            dict(
                status="complete",
                completed=1,
                total=1,
                updated_at="2026-01-01T10:00:00+00:00",
            )
        )
    )
    path = tmp_path / "results.jsonl"
    path.write_text(json.dumps(row) + "\n")
    return path


@pytest.mark.parametrize(
    "damage", ["duplicate", "bad_last_row", "unknown_topic", "wrong_count"]
)
def test_invalid_export_opens_no_database(tmp_path, damage):
    path = export(tmp_path)
    text = path.read_text()
    if damage == "duplicate":
        path.write_text(text * 2)
    elif damage == "bad_last_row":
        path.write_text(text + "{bad\n")
    elif damage == "unknown_topic":
        path.write_text(text.replace("T12543", "T00000000"))
    else:
        path.write_text("")
    with patch("ricgraph_topics.minilm_import.GraphStore.from_ini") as connect:
        with pytest.raises(ValueError):
            import_minilm(path, tmp_path / "ricgraph.ini", False)
        connect.assert_not_called()


@pytest.mark.parametrize(
    ("method", "previous_date", "expected"),
    [
        ("other-model", "2025-01-01T10:00:00+00:00", "withheld"),
        ("original-fusion-v1", "2027-01-01T10:00:00+00:00", "withheld"),
        ("original-fusion-v1", "2025-01-01T10:00:00+00:00", "written"),
    ],
)
def test_changed_import_respects_method_and_date(
    tmp_path, method, previous_date, expected
):
    path = export(tmp_path)
    store = Mock()
    # A changed abstract may yield exactly the same topic IDs.
    state = ProcessingState(
        "old-fingerprint",
        ("https://openalex.org/T12543",),
        "revision",
        source="pure",
        artifact_created_at=previous_date,
        method=method,
    )
    store.get_state.return_value = state
    with patch("ricgraph_topics.minilm_import.GraphStore.from_ini", return_value=store):
        report = import_minilm(path, tmp_path / "ricgraph.ini", False)
    assert report[expected] == 1
    if expected == "withheld":
        store.replace_topics.assert_not_called()
    else:
        _, result, prior = store.replace_topics.call_args.args
        assert prior == state and result.fingerprint != state.fingerprint
        assert result.topic_ids == state.topic_ids
