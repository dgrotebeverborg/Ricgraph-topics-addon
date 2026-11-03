"""Acceptance on disposable fixtures, exercising the actual graph/cache/Flask stack."""

from dataclasses import asdict
from types import SimpleNamespace
from flask import Flask
from ricgraph_topics.cache import ClassificationCache
from ricgraph_topics.catalog import fingerprint
from ricgraph_topics.classifier import Classification
from ricgraph_topics.explorer import create_topics_blueprint
from ricgraph_topics.explorer.queries import GraphQueries
from ricgraph_topics.models import AbstractRecord
from ricgraph_topics.pipeline import run_pipeline


class FixedClassifier:
    pipeline_fingerprint = "fixture-pipeline"

    def __init__(self):
        self.model = SimpleNamespace(chat_calls=0)

    def classify(self, record):
        self.model.chat_calls += 1
        topic = (
            "https://openalex.org/T999999991"
            if record.abstract == "first"
            else "https://openalex.org/T999999992"
        )
        return Classification(
            (topic,),
            "fixture-model",
            fingerprint(
                {"record": asdict(record), "pipeline": self.pipeline_fingerprint}
            ),
        )


def test_process_repeat_change_rebuild_and_explorer(store, tmp_path):
    graph, doi = store
    classifier = FixedClassifier()
    record = AbstractRecord(doi, "journal article", "first")
    with ClassificationCache(tmp_path / "cache.db") as cache:
        assert run_pipeline([record], classifier, graph, cache).succeeded == 1
        assert run_pipeline([record], classifier, graph, cache).model_calls == 0
        changed = AbstractRecord(doi, "journal article", "changed")
        assert run_pipeline([changed], classifier, graph, cache).model_calls == 1
        assert graph.get_state(doi).topic_ids == ("https://openalex.org/T999999992",)
        # Rebuild the complete fixture graph (not the surrounding harvested test copy).
        graph.query(
            "MATCH(n:RicgraphNode) WHERE n._key IN $keys DETACH DELETE n",
            keys=[
                doi + "|doi",
                "t999999991|openalex_topic",
                "t999999992|openalex_topic",
            ],
        )
        graph.query(
            "CREATE(:RicgraphNode {_key:$key,name:'DOI',value:$doi,comment:'Restored publication'})",
            key=doi + "|doi",
            doi=doi,
        )
        restored = run_pipeline([changed], classifier, graph, cache)
        assert (
            restored.cache_hits == 1
            and restored.model_calls == 0
            and restored.succeeded == 1
        )
        app = Flask(__name__)
        app.register_blueprint(create_topics_blueprint(lambda: GraphQueries(graph)))
        response = app.test_client().get(
            "/topicspage/", query_string={"topic": "https://openalex.org/T999999992"}
        )
        assert response.status_code == 200 and doi.encode() in response.data
        assert b"Restored publication" in response.data
