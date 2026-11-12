from dataclasses import replace
import pytest
from test_transfer_artifacts import artifact


class Store:
    def __init__(self):
        self.state = None
        self.writes = 0
        self.checks = 0
        self.schemas = 0

    def validate_target(self, value, name="DOI", category=None):
        self.checks += 1

    def get_state(self, value, name="DOI"):
        return self.state

    def ensure_schema(self):
        self.schemas += 1

    def replace_topics(self, record, result, expected):
        from ricgraph_topics.graph import ProcessingState

        self.writes += 1
        self.state = ProcessingState(
            result.fingerprint,
            tuple(sorted(result.topic_ids)),
            "revision",
            True,
            record.source,
            result.artifact_created_at,
            result.artifact_digest,
        )


def test_import_uses_reviewed_topics_and_repeating_does_not_write():
    from ricgraph_topics.transfer import import_results

    data = artifact()
    data["records"][0]["selected_topic_ids"] = ["https://openalex.org/T2"]
    store = Store()
    report = import_results(data, store)
    assert report["written"] == 1
    assert store.state.topic_ids == ("https://openalex.org/T2",)
    again = import_results(data, store)
    assert again["unchanged"] == 1 and store.writes == 1


def test_dry_run_and_skip_never_mutate_graph():
    from ricgraph_topics.transfer import import_results

    data = artifact()
    store = Store()
    assert import_results(data, store, dry_run=True)["would_write"] == 1
    assert store.writes == store.schemas == 0
    data["records"][0]["decision"] = "skip"
    assert import_results(data, store)["skipped"] == 1
    assert store.writes == store.schemas == 0


def test_validate_whole_artifact_before_any_graph_access():
    from ricgraph_topics.transfer import import_results

    data = artifact()
    data["records"][0]["selected_topic_ids"] = ["https://openalex.org/T9"]
    store = Store()
    with pytest.raises(ValueError):
        import_results(data, store)
    assert store.writes == store.checks == 0


def test_source_protection_and_newer_artifact_prevent_replacement():
    from ricgraph_topics.transfer import import_results

    data = artifact()
    store = Store()
    import_results(data, store)
    store.state = replace(store.state, artifact_created_at="2099-01-01T00:00:00+00:00")
    report = import_results(data, store)
    assert report["failed"] == 1 and store.writes == 1


def test_not_classifiable_include_clears_while_skip_preserves():
    from ricgraph_topics.artifacts import create_artifact
    from ricgraph_topics.transfer import import_results
    from test_transfer_artifacts import sample, Classifier

    store = Store()
    import_results(artifact(), store)

    class Empty(Classifier):
        def predict(self, *args):
            return {"status": "not_classifiable", "candidates": [], "truncated": False}

    data = create_artifact([sample()], Empty())
    data["records"][0]["decision"] = "skip"
    import_results(data, store)
    assert len(store.state.topic_ids) == 1
    data["records"][0]["decision"] = "include"
    import_results(data, store)
    assert store.state.topic_ids == ()
