from types import SimpleNamespace
import pytest
from ricgraph_topics.models import AbstractRecord
from ricgraph_topics.classifier import Classification
from ricgraph_topics.catalog import fingerprint
from ricgraph_topics.graph import ProcessingState, MissingPublication
from dataclasses import asdict


class Classifier:
    pipeline_fingerprint = "pipeline1"

    def __init__(self):
        self.model = SimpleNamespace(chat_calls=0)

    def classify(self, record):
        self.model.chat_calls += 1
        return Classification(
            ("https://openalex.org/T1",),
            "model",
            fingerprint(
                {"record": asdict(record), "pipeline": self.pipeline_fingerprint}
            ),
        )


class Store:
    def __init__(self, dois):
        self.states = dict.fromkeys(dois)
        self.fail = None
        self.writes = 0

    def get_state(self, doi):
        if doi not in self.states:
            raise MissingPublication("missing")
        return self.states[doi]

    def replace_topics(self, r, result, expected):
        if self.fail == "before":
            raise RuntimeError("before commit")
        assert self.states[r.doi] == expected
        self.writes += 1
        self.states[r.doi] = ProcessingState(
            result.fingerprint, result.topic_ids, str(self.writes)
        )
        if self.fail == "after":
            raise RuntimeError("after commit")


def test_repeat_change_new_and_rebuilt_graph_reuse_cache(tmp_path):
    from ricgraph_topics.cache import ClassificationCache
    from ricgraph_topics.pipeline import run_pipeline

    a = AbstractRecord("10.1234/a", "article", "one")
    b = AbstractRecord("10.1234/b", "article", "two")
    classifier = Classifier()
    store = Store([a.doi, b.doi])
    with ClassificationCache(tmp_path / "cache.db") as cache:
        first = run_pipeline([a], classifier, store, cache)
        assert first.succeeded == 1 and first.model_calls == 1
        second = run_pipeline([a], classifier, store, cache)
        assert second.unchanged == 1 and second.model_calls == 0 and store.writes == 1
        changed = run_pipeline(
            [AbstractRecord(a.doi, a.category, "changed"), b], classifier, store, cache
        )
        assert changed.succeeded == 2 and changed.model_calls == 2
        rebuilt = Store([a.doi, b.doi])
        restored = run_pipeline([a, b], classifier, rebuilt, cache)
        assert (
            restored.cache_hits == 2
            and restored.model_calls == 0
            and restored.succeeded == 2
        )
        classifier.pipeline_fingerprint = "model-changed"
        assert run_pipeline([a], classifier, rebuilt, cache).model_calls == 1


@pytest.mark.parametrize("failure", ["before", "after"])
def test_resume_after_failure_avoids_repeating_model_work(tmp_path, failure):
    from ricgraph_topics.cache import ClassificationCache
    from ricgraph_topics.pipeline import run_pipeline

    record = AbstractRecord("10.1234/a", "article", "one")
    store = Store([record.doi])
    classifier = Classifier()
    with ClassificationCache(tmp_path / "cache.db") as cache:
        store.fail = failure
        assert run_pipeline([record], classifier, store, cache).failed == 1
        store.fail = None
        report = run_pipeline([record], classifier, store, cache)
        assert report.failed == 0 and report.model_calls == 0
        assert (report.unchanged if failure == "after" else report.cache_hits) == 1


def test_missing_doi_does_not_call_model_and_reprocess_bypasses_cache(tmp_path):
    from ricgraph_topics.cache import ClassificationCache
    from ricgraph_topics.pipeline import run_pipeline

    record = AbstractRecord("10.1234/a", "article", "one")
    store = Store([])
    classifier = Classifier()
    with ClassificationCache(tmp_path / "cache.db") as cache:
        report = run_pipeline([record], classifier, store, cache)
        assert report.failed == 1 and report.model_calls == 0
        store.states[record.doi] = None
        run_pipeline([record], classifier, store, cache)
        assert (
            run_pipeline([record], classifier, store, cache, reprocess=True).model_calls
            == 1
        )


def test_writer_lock_refuses_second_writer(tmp_path):
    from ricgraph_topics.locking import WriterLock, WriterBusy

    with WriterLock(tmp_path / "writer.lock"):
        with pytest.raises(WriterBusy):
            with WriterLock(tmp_path / "writer.lock"):
                pass
    with WriterLock(tmp_path / "writer.lock"):
        pass


@pytest.mark.parametrize("reprocess", [False, True])
def test_openalex_cannot_replace_previous_pure_result(tmp_path, reprocess):
    from ricgraph_topics.cache import ClassificationCache
    from ricgraph_topics.pipeline import run_pipeline

    record = AbstractRecord("10.1234/a", "article", "OpenAlex")
    store = Store([record.doi])
    store.states[record.doi] = ProcessingState("old", (), "revision", source="pure")
    classifier = Classifier()
    with ClassificationCache(tmp_path / "cache.db") as cache:
        report = run_pipeline([record], classifier, store, cache, reprocess=reprocess)
    assert report.source_protected == 1
    assert report.succeeded == report.failed == report.model_calls == store.writes == 0
