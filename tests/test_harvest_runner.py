from pathlib import Path
import json
import sys


def test_failed_harvest_never_runs_topics(tmp_path):
    from ricgraph_topics.harvest import run_harvest

    marker = tmp_path / "called"
    result = run_harvest(
        [sys.executable, "-c", "raise SystemExit(7)"],
        tmp_path / "config",
        tmp_path / "runs",
        topics_command=[
            sys.executable,
            "-c",
            f'open({str(marker)!r},"w").write("called")',
        ],
    )
    assert (
        result["harvest_exit"] == 7
        and result["topics_exit"] is None
        and not marker.exists()
    )


def test_each_harvest_gets_new_output_directory_and_empty_cannot_reuse_csv(tmp_path):
    from ricgraph_topics.harvest import run_harvest

    cfg = tmp_path / "config"
    cfg.write_text("test")
    read_manifest = [
        sys.executable,
        "-c",
        'import json,sys; p=sys.argv[sys.argv.index("--input")+1]; d=json.load(open(p)); print(len(d["files"]))',
    ]
    first = run_harvest(
        [sys.executable, "-c", 'open("openalex_abstracts-2026.csv","w").write("test")'],
        cfg,
        tmp_path / "runs",
        topics_command=read_manifest,
    )
    second = run_harvest(
        [sys.executable, "-c", "pass"],
        cfg,
        tmp_path / "runs",
        topics_command=read_manifest,
    )
    assert first["run_dir"] != second["run_dir"]
    assert len(json.loads(Path(first["manifest"]).read_text())["files"]) == 1
    assert json.loads(Path(second["manifest"]).read_text())["files"] == []
    assert first["topics_exit"] == second["topics_exit"] == 0


def test_topics_failure_does_not_change_successful_harvest_status(tmp_path):
    from ricgraph_topics.harvest import run_harvest

    result = run_harvest(
        [sys.executable, "-c", "pass"],
        tmp_path / "cfg",
        tmp_path / "runs",
        topics_command=[sys.executable, "-c", "raise SystemExit(3)"],
    )
    assert result["harvest_exit"] == 0 and result["topics_exit"] == 3


def test_pure_wrapper_declares_source_and_selects_pure_files(tmp_path):
    from ricgraph_topics.harvest import run_harvest

    result = run_harvest(
        [
            sys.executable,
            "-c",
            'open("pure_resout_abstracts-2026.csv","w").write("test"); open("openalex_abstracts-old.csv","w").write("stale")',
        ],
        tmp_path / "config",
        tmp_path / "runs",
        source="pure",
        topics_command=[sys.executable, "-c", "pass"],
    )
    assert json.loads(Path(result["manifest"]).read_text()) == {
        "source": "pure",
        "files": ["pure_resout_abstracts-2026.csv"],
    }
