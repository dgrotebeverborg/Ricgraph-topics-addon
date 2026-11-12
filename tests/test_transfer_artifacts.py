from copy import deepcopy
import pytest


class Classifier:
    metadata = {"method": "openalex-v2", "model_digest": "test-digest"}
    calls = 0

    def predict(self, title, abstract, venue=""):
        self.calls += 1
        return {
            "status": "classified",
            "candidates": [
                {
                    "id": "https://openalex.org/T1",
                    "name": "Topic",
                    "description": "Description",
                    "score": 0.8,
                },
                {
                    "id": "https://openalex.org/T2",
                    "name": "Other",
                    "description": "Other description",
                    "score": 0.1,
                },
            ],
            "truncated": False,
        }


def sample():
    from ricgraph_topics.transfer_inputs import InputRecord

    return InputRecord(
        "DOI", "10.1234/x", "journal article", "pure", "Title", "Abstract"
    )


def artifact():
    from ricgraph_topics.artifacts import create_artifact

    return create_artifact([sample()], Classifier())


def test_export_defaults_to_primary_and_review_can_select_alternative():
    from ricgraph_topics.artifacts import validate_artifact

    a = artifact()
    assert a["records"][0]["selected_topic_ids"] == ["https://openalex.org/T1"]
    a["records"][0]["selected_topic_ids"] = ["https://openalex.org/T2"]
    validate_artifact(a)
    a["records"][0]["decision"] = "skip"
    validate_artifact(a)


def test_unreviewable_content_change_and_unknown_selection_are_rejected():
    from ricgraph_topics.artifacts import validate_artifact

    a = artifact()
    a["records"][0]["input"]["abstract"] = "tampered"
    with pytest.raises(ValueError):
        validate_artifact(a)
    a = artifact()
    a["records"][0]["selected_topic_ids"] = ["https://openalex.org/T3"]
    with pytest.raises(ValueError):
        validate_artifact(a)


def test_existing_artifact_or_review_not_overwritten_or_reclassified(tmp_path):
    from ricgraph_topics.artifacts import export_classifications

    p = tmp_path / "out.json"
    p.write_text("keep")
    c = Classifier()
    with pytest.raises(FileExistsError):
        export_classifications([sample()], c, p)
    assert c.calls == 0 and p.read_text() == "keep"
    p.unlink()
    review = p.with_suffix(".md")
    review.write_text("review keep")
    with pytest.raises(FileExistsError):
        export_classifications([sample()], c, p)
    assert c.calls == 0 and not p.exists()


def test_export_is_readable_and_roundtrips(tmp_path):
    from ricgraph_topics.artifacts import export_classifications, read_artifact

    p = tmp_path / "out.json"
    export_classifications([sample()], Classifier(), p)
    a = read_artifact(p)
    assert a["records"][0]["input"]["value"] == "10.1234/x"
    assert "Abstract" in p.with_suffix(".md").read_text()
    assert "Topic" in p.with_suffix(".md").read_text()


def test_wrong_schema_duplicate_identity_and_nan_rejected(tmp_path):
    from ricgraph_topics.artifacts import validate_artifact, read_artifact

    a = artifact()
    a["schema"] = "wrong"
    with pytest.raises(ValueError):
        validate_artifact(a)
    a = artifact()
    a["records"].append(deepcopy(a["records"][0]))
    with pytest.raises(ValueError):
        validate_artifact(a)
    p = tmp_path / "bad.json"
    p.write_text('{"bad":NaN}')
    with pytest.raises(ValueError):
        read_artifact(p)
