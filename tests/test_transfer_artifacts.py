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


class FourTopics(Classifier):
    def predict(self, title, abstract, venue=""):
        return {
            "status": "classified",
            "candidates": [
                {"id": f"https://openalex.org/T{i}", "name": f"Topic {i}",
                 "description": f"Description {i}", "score": score}
                for i, score in enumerate((0.4, 0.25, 0.15, 0.1), 1)
            ],
            "truncated": False,
        }


@pytest.mark.parametrize("threshold,maximum,expected", [
    (0.1, 4, ["https://openalex.org/T1", "https://openalex.org/T2", "https://openalex.org/T3"]),
    (0.05, 4, ["https://openalex.org/T1", "https://openalex.org/T2", "https://openalex.org/T3", "https://openalex.org/T4"]),
    (0.1, 2, ["https://openalex.org/T1", "https://openalex.org/T2"]),
    (0.4, 4, []),
])
def test_threshold_selection_strict_boundary_limit_and_no_fallback(tmp_path, threshold, maximum, expected):
    from ricgraph_topics.artifacts import export_classifications, read_artifact

    path = tmp_path / "threshold.json"
    export_classifications([sample()], FourTopics(), path,
                           selection_policy={"threshold": threshold, "max_topics": maximum})
    a = read_artifact(path)
    assert a["records"][0]["selected_topic_ids"] == expected
    assert len(a["records"][0]["prediction"]["candidates"]) == 4
    assert a["provenance"]["selection_policy"] == {
        "threshold": threshold, "max_topics": maximum, "operator": ">"}
    assert "score >" in path.with_suffix(".md").read_text()
    a["provenance"]["selection_policy"]["threshold"] = 0.9
    with pytest.raises(ValueError, match="integrity"):
        from ricgraph_topics.artifacts import validate_artifact
        validate_artifact(a)


@pytest.mark.parametrize("policy", [
    {"threshold": float("nan"), "max_topics": 4},
    {"threshold": float("inf"), "max_topics": 4},
    {"threshold": -0.1, "max_topics": 4},
    {"threshold": 1.1, "max_topics": 4},
    {"threshold": True, "max_topics": 4},
    {"threshold": 0.1, "max_topics": 0},
    {"threshold": 0.1, "max_topics": 5},
    {"threshold": 0.1, "max_topics": 1.5},
    {"threshold": 0.1, "max_topics": True},
])
def test_invalid_selection_policy_rejected_before_inference(policy):
    from ricgraph_topics.artifacts import create_artifact

    class NeverLoad(Classifier):
        def predict(self, *args):
            pytest.fail("Invalid policy must fail before inference")

    with pytest.raises(ValueError, match="selection policy"):
        create_artifact([sample()], NeverLoad(), selection_policy=policy)
