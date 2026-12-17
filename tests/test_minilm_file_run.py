import csv
import json
import sqlite3

from ricgraph_topics import minilm_file_run as runner


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["NAME", "VALUE", "CATEGORY", "ABSTRACT"])
        writer.writerows(rows)


def test_source_priority_dedup_html_and_conflict_quarantine(tmp_path):
    pure = tmp_path / "pure.csv"
    oa = tmp_path / "oa.csv"
    media = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
    write_csv(
        pure,
        [
            ["DOI", "10.1234/a", "journal article", "<p>Pure text.</p>"],
            ["DOI", "10.1234/a", "journal article", "<p>Pure text.</p>"],
            ["DOI", "10.1234/b", "journal article", "one"],
            ["DOI", "10.1234/b", "journal article", "two"],
            ["PURE_ID_PRESS_MEDIA", media, "press media", "Media text"],
            ["DOI", "10.1234/empty", "journal article", "<p></p>"],
        ],
    )
    write_csv(
        oa,
        [
            ["DOI", "10.1234/a", "journal article", "OA text"],
            ["DOI", "10.1234/b", "journal article", "Fallback"],
            ["DOI", "10.1234/c", "journal article", "OA only"],
        ],
    )
    db = sqlite3.connect(tmp_path / "state.sqlite")
    runner.prepare(db, [("pure", pure), ("openalex", oa)], tmp_path)
    rows = db.execute(
        "select name,value,source,abstract from selected order by value"
    ).fetchall()
    assert rows == [
        ("DOI", "10.1234/a", "pure", "Pure text."),
        ("DOI", "10.1234/c", "openalex", "OA only"),
        ("PURE_ID_PRESS_MEDIA", media, "pure", "Media text"),
    ]
    assert db.execute("select count(*) from conflicts").fetchone()[0] == 1
    assert (tmp_path / "input-report.json").exists()


def test_cache_survives_absence_and_tracks_current_input_and_pipeline(tmp_path):
    source = tmp_path / "pure.csv"
    row = ["DOI", "10.1234/a", "journal article", "Text"]
    db = sqlite3.connect(tmp_path / "state.sqlite")
    write_csv(source, [row])
    runner.prepare(db, [("pure", source)], tmp_path)
    cached = dict(
        record=dict(
            name=row[0],
            value=row[1],
            category=row[2],
            source="pure",
            abstract=row[3],
            title="",
        ),
        origin=dict(path=str(source), row=2),
        classification=dict(fingerprint="initial"),
    )
    db.execute(
        "INSERT INTO results VALUES (?,?,?,?,?)",
        (*row[:2], "pipeline", json.dumps(cached), 1.0),
    )
    db.commit()

    def refresh(rows, pipeline="pipeline"):
        write_csv(source, rows)
        runner.prepare(db, [("pure", source)], tmp_path)
        runner.refresh_cache(db, pipeline)
        return [
            json.loads(result)
            for (result,) in db.execute("SELECT json FROM current_results")
        ]

    assert refresh([]) == []
    assert refresh([row]) == [cached]
    (returned,) = refresh([["DOI", "10.1234/b", "dataset", "Other"], row])
    assert returned["origin"]["row"] == 3
    assert refresh([row], "different pipeline") == []
    db.execute(
        "INSERT INTO results VALUES (?,?,?,?,?)",
        (*row[:2], "pipeline", json.dumps(cached), 1.0),
    )
    assert refresh([[*row[:3], "Changed"]]) == []


def test_large_abstract_is_preserved_without_csv_field_failure(tmp_path):
    source = tmp_path / "large.csv"
    text = "long abstract sentence. " * 10000
    write_csv(source, [["DOI", "10.1234/long", "journal article", text]])
    db = sqlite3.connect(tmp_path / "state.sqlite")
    runner.prepare(db, [("pure", source)], tmp_path)
    assert db.execute("select abstract from selected").fetchone()[0] == text.strip()


def test_invalid_records_are_reported_before_they_can_block_processing(tmp_path):
    source = tmp_path / "bad.csv"
    write_csv(
        source,
        [
            [
                "PURE_ID_PRESS_MEDIA",
                "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
                "journal article",
                "wrong category",
            ],
            ["DOI", "10.1234/nul", "journal article", "bad\0text"],
            ["DOI", "10.1234/good", "journal article", "Good"],
        ],
    )
    db = sqlite3.connect(tmp_path / "state.sqlite")
    runner.prepare(db, [("pure", source)], tmp_path)
    assert db.execute("select value from selected").fetchall() == [("10.1234/good",)]
    import json

    assert (
        json.loads((tmp_path / "input-report.json").read_text())["counts"][
            "invalid_record"
        ]
        == 2
    )


def test_finished_checkpoint_updates_stale_progress_with_no_pending_records(tmp_path):
    source = tmp_path / "one.csv"
    write_csv(source, [["DOI", "10.1234/a", "journal article", "Text"]])
    db = sqlite3.connect(tmp_path / "state.sqlite")
    runner.prepare(db, [("pure", source)], tmp_path)
    db.execute("insert into results values ('DOI','10.1234/a','pipeline','{}',1.0)")
    db.commit()
    import time
    import json

    runner.write_progress(tmp_path, time.time(), 0, 1, 1)
    assert json.loads((tmp_path / "progress.json").read_text())["status"] == "running"
    runner.write_progress(tmp_path, time.time(), 0, 1, 1, exported=True)
    assert json.loads((tmp_path / "progress.json").read_text())["status"] == "complete"
