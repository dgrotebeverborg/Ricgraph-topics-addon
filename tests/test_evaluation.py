import json
import os
from pathlib import Path
import subprocess
import sys
import pytest


@pytest.mark.parametrize(
    "reply,status,method",
    [
        ('{"topics":[]}', 0, "original-fusion"),
        ("invalid JSON", 1, "original-fusion"),
        ('{"topic_ids":[]}', 0, "candidate-llm"),
        ("invalid JSON", 1, "candidate-llm"),
    ],
)
def test_evaluation_retains_success_or_error_without_exposing_abstract(
    tmp_path, server, reply, status, method
):
    url, state = server
    state["reply"] = reply
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "topics.jsonl").write_text(
        '{"id":"https://openalex.org/T1","display_name":"Water","description":"Research"}\n'
    )
    (tmp_path / "abstracts.csv").write_text(
        "NAME,CATEGORY,VALUE,ABSTRACT\nDOI,article,10.1234/a,private-text\n"
    )
    (tmp_path / "manifest.json").write_text(
        '{"source":"openalex","files":["abstracts.csv"]}'
    )
    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts/evaluate_topics.py"),
            "--input",
            "manifest.json",
            "--catalog",
            "topics.jsonl",
            "--cache",
            "cache.json",
            "--output",
            "report.json",
            "--models",
            "local:latest",
            "--embedding-model",
            "local:latest",
            "--base-url",
            url,
            *(["--method", method] if method != "original-fusion" else []),
        ],
        cwd=tmp_path,
        env=dict(os.environ, PYTHONPATH=str(root / "src")),
        capture_output=True,
        text=True,
    )
    assert result.returncode == status, result.stderr
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["status"] == "human_review_pending"
    assert report["method"] == method
    row = report["models"][0]["results"][0]
    assert row["status"] == ("ok" if status == 0 else "error")
    assert row["human_relevance"] is None
    assert ("topic_ids" in row) == (status == 0)
    assert (
        "private-text"
        not in (tmp_path / "report.json").read_text() + result.stdout + result.stderr
    )
