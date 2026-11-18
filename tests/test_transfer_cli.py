import json
import pytest
from test_transfer_inputs import manifest
from test_transfer_artifacts import Classifier, artifact


@pytest.mark.parametrize("extra,expected,threshold,maximum", [
    ([], ["https://openalex.org/T1"], 0.1, 4),
    (["--threshold", "0.05", "--max-topics", "4"],
     ["https://openalex.org/T1", "https://openalex.org/T2"], 0.05, 4),
    (["--threshold", "0.05", "--max-topics", "1"],
     ["https://openalex.org/T1"], 0.05, 1),
    (["--threshold", "0.8"], [], 0.8, 4),
])
def test_classify_cli_produces_file_without_graph_or_ollama(
    tmp_path, monkeypatch, capsys, extra, expected, threshold, maximum
):
    from ricgraph_topics.cli import main
    from ricgraph_topics import openalex_classifier, graph

    monkeypatch.setattr(
        openalex_classifier, "OpenAlexClassifier", lambda *a, **k: Classifier()
    )
    monkeypatch.setattr(
        graph.GraphStore,
        "from_ini",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("No graph in classify")),
    )
    p = manifest(
        tmp_path,
        [
            {
                "NAME": "DOI",
                "VALUE": "10.1234/x",
                "CATEGORY": "journal article",
                "ABSTRACT": "Text",
            }
        ],
    )
    out = tmp_path / "out.json"
    assert (
        main(
            [
                "classify",
                "--input",
                str(p),
                "--model-dir",
                str(tmp_path / "model"),
                "--model-manifest",
                str(tmp_path / "model.json"),
                "--taxonomy",
                str(tmp_path / "topics.json"),
                "--output",
                str(out),
            ] + extra
        )
        == 0
    )
    assert out.exists()
    assert json.loads(capsys.readouterr().out)["records"] == 1
    result = json.loads(out.read_text())
    assert result["records"][0]["selected_topic_ids"] == expected
    assert result["provenance"]["selection_policy"] == {
        "threshold": threshold, "max_topics": maximum, "operator": ">"}


@pytest.mark.parametrize("option,value", [
    ("--threshold", "nan"), ("--threshold", "inf"),
    ("--threshold", "-0.1"), ("--threshold", "1.1"),
    ("--max-topics", "0"), ("--max-topics", "5"),
])
def test_invalid_selection_cli_rejected_before_model(tmp_path, monkeypatch, option, value):
    from ricgraph_topics.cli import main
    from ricgraph_topics import openalex_classifier

    monkeypatch.setattr(openalex_classifier, "OpenAlexClassifier",
                        lambda *a, **k: pytest.fail("Model must not load"))
    with pytest.raises(SystemExit) as error:
        main(["classify", "--input", str(tmp_path / "missing.json"),
              "--model-dir", str(tmp_path), "--model-manifest", str(tmp_path / "model.json"),
              "--taxonomy", str(tmp_path / "topics.json"), "--output", str(tmp_path / "out.json"),
              option, value])
    assert error.value.code == 2


def test_import_cli_no_model_and_returns_error_for_failed_targets(
    tmp_path, monkeypatch, capsys
):
    from ricgraph_topics.cli import main
    from ricgraph_topics import graph, openalex_classifier
    from test_transfer_import import Store

    monkeypatch.setattr(
        openalex_classifier,
        "OpenAlexClassifier",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("No inference in import")),
    )

    class Missing(Store):
        def validate_target(self, *args, **kwargs):
            raise graph.MissingPublication("not present")

        def close(self):
            pass

    monkeypatch.setattr(graph.GraphStore, "from_ini", lambda *a, **k: Missing())
    p = tmp_path / "result.json"
    p.write_text(json.dumps(artifact()))
    assert (
        main(
            [
                "import",
                "--input",
                str(p),
                "--ricgraph-ini",
                str(tmp_path / "graph.ini"),
                "--dry-run",
            ]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().out)["failed"] == 1
