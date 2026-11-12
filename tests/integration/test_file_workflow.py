"""Real import/Explorer chain on the guarded disposable database only."""

import uuid
from flask import Flask
from ricgraph_topics.artifacts import export_classifications, read_artifact
from ricgraph_topics.transfer import import_results, artifact_topics
from ricgraph_topics.transfer_inputs import InputRecord
from ricgraph_topics.explorer.queries import GraphQueries
from ricgraph_topics.explorer.views import create_topics_blueprint


def test_file_export_review_import_repeat_and_explorer(store, tmp_path):
    graph, doi = store
    uid = str(uuid.uuid4())
    key = uid + "|pure_id_press_media"
    graph.query(
        "CREATE(n:RicgraphNode {_key:$key,name:'PURE_ID_PRESS_MEDIA',value:$value,category:'press media',comment:'Media fixture'})",
        key=key,
        value=uid,
    )
    topics = list(graph.topics.values())

    class Classifier:
        metadata = {"method": "test-file-classifier", "model_digest": "test"}
        calls = 0

        def predict(self, *args):
            self.calls += 1
            return {
                "status": "classified",
                "truncated": False,
                "candidates": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "description": t.description,
                        "score": score,
                    }
                    for t, score in zip(topics, [0.8, 0.1])
                ],
            }

    c = Classifier()
    try:
        rows = [
            InputRecord(
                "DOI", doi, "journal article", "pure", "Publication fixture", "Text"
            ),
            InputRecord(
                "PURE_ID_PRESS_MEDIA",
                uid,
                "press media",
                "pure",
                "Media fixture",
                "Text",
            ),
        ]
        path = tmp_path / "results.json"
        export_classifications(rows, c, path)
        assert c.calls == 2
        data = read_artifact(path)
        for row in data["records"]:
            row["selected_topic_ids"] = [topics[1].id]
        graph.topics = {t.id: t for t in artifact_topics(data)}
        assert import_results(data, graph, dry_run=True)["would_write"] == 2
        assert graph.get_state(doi) is None
        assert import_results(data, graph)["written"] == 2
        assert import_results(data, graph)["unchanged"] == 2
        assert c.calls == 2
        assert graph.get_state(uid, name="PURE_ID_PRESS_MEDIA").topic_ids == (
            topics[1].id,
        )
        app = Flask(__name__)
        app.register_blueprint(create_topics_blueprint(lambda: GraphQueries(graph)))
        response = app.test_client().get(
            "/topicspage/", query_string={"topic": topics[1].id}
        )
        assert response.status_code == 200
        assert b"Media fixture" in response.data
        response = app.test_client().get(
            "/topicspage/", query_string={"name": "PURE_ID_PRESS_MEDIA", "value": uid}
        )
        assert response.status_code == 200 and b"Media fixture" in response.data
    finally:
        graph.query("MATCH(n:RicgraphNode {_key:$key}) DETACH DELETE n", key=key)
