"""Operational MiniLM run: harvest files in, local result files out; no graph code."""

import argparse
import csv
import dataclasses
import hashlib
import json
from pathlib import Path
import sqlite3
import time


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    temporary.replace(path)


def prepare(db, sources, output):
    from ricgraph_topics.inputs import _abstract_text
    from ricgraph_topics.identity import normalize_target
    from ricgraph_topics.transfer_inputs import InputRecord

    csv.field_size_limit(64 * 1024 * 1024)
    inventory = [{"source": s, "path": str(p), "sha256": digest(p)} for s, p in sources]
    signature = hashlib.sha256(
        json.dumps(inventory, sort_keys=True).encode()
    ).hexdigest()
    db.executescript("""
      CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS raw(source TEXT,name TEXT,value TEXT,category TEXT,abstract TEXT,path TEXT,rownum INTEGER,PRIMARY KEY(source,name,value));
      CREATE TABLE IF NOT EXISTS conflicts(name TEXT,value TEXT,reason TEXT,PRIMARY KEY(name,value));
      CREATE TABLE IF NOT EXISTS selected(name TEXT,value TEXT,category TEXT,source TEXT,abstract TEXT,path TEXT,rownum INTEGER,PRIMARY KEY(name,value));
      CREATE TABLE IF NOT EXISTS results(name TEXT,value TEXT,pipeline TEXT,json TEXT,seconds REAL,PRIMARY KEY(name,value));
    """)
    previous = db.execute("SELECT value FROM meta WHERE key='inputs'").fetchone()
    if previous:
        if previous[0] != signature:
            raise ValueError("input changed; use a new run directory")
        return
    for table in ("raw", "conflicts", "selected", "results"):
        db.execute("DELETE FROM " + table)
    counts = {
        "rows": 0,
        "duplicates": 0,
        "empty_abstract": 0,
        "invalid_identity": 0,
        "invalid_record": 0,
    }
    for source, path in sources:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            headers = reader.fieldnames or []
            if not {"NAME", "VALUE", "CATEGORY", "ABSTRACT"}.issubset(headers) or len(
                headers
            ) != len(set(headers)):
                raise ValueError("Invalid CSV headers: " + str(path))
            for number, row in enumerate(reader, 2):
                counts["rows"] += 1
                if None in row or any(v is None for v in row.values()):
                    raise ValueError(
                        "Invalid CSV row: " + str(path) + ":" + str(number)
                    )
                name = row["NAME"].strip()
                category = row["CATEGORY"].strip()
                try:
                    value = normalize_target(name, row["VALUE"].strip())
                    if not category or category in {"person", "organization", "topic"}:
                        raise ValueError("invalid category")
                except ValueError:
                    counts["invalid_identity"] += 1
                    continue
                abstract = _abstract_text(row["ABSTRACT"], source)
                if not abstract:
                    counts["empty_abstract"] += 1
                    continue
                try:
                    InputRecord(name, value, category, source, "", abstract)
                except ValueError:
                    counts["invalid_record"] += 1
                    continue
                prior = db.execute(
                    "SELECT category,abstract FROM raw WHERE source=? AND name=? AND value=?",
                    (source, name, value),
                ).fetchone()
                if prior:
                    if prior != (category, abstract):
                        db.execute(
                            "INSERT OR IGNORE INTO conflicts VALUES (?,?,?)",
                            (
                                name,
                                value,
                                "different category or abstract within source",
                            ),
                        )
                    else:
                        counts["duplicates"] += 1
                else:
                    db.execute(
                        "INSERT INTO raw VALUES (?,?,?,?,?,?,?)",
                        (source, name, value, category, abstract, str(path), number),
                    )
    db.execute(
        """INSERT OR IGNORE INTO conflicts SELECT name,value,'different category across sources' FROM raw GROUP BY name,value HAVING COUNT(DISTINCT category)>1"""
    )
    db.execute("""INSERT INTO selected SELECT r.name,r.value,r.category,r.source,r.abstract,r.path,r.rownum FROM raw r
      WHERE NOT EXISTS (SELECT 1 FROM conflicts c WHERE c.name=r.name AND c.value=r.value)
      AND (r.source='pure' OR NOT EXISTS (SELECT 1 FROM raw p WHERE p.name=r.name AND p.value=r.value AND p.source='pure'))""")
    counts["selected"] = db.execute("SELECT COUNT(*) FROM selected").fetchone()[0]
    counts["conflicting_identities"] = db.execute(
        "SELECT COUNT(*) FROM conflicts"
    ).fetchone()[0]
    counts["selected_by_source"] = dict(
        db.execute("SELECT source,count(*) FROM selected GROUP BY source")
    )
    counts["selected_by_category"] = dict(
        db.execute("SELECT category,count(*) FROM selected GROUP BY category")
    )
    atomic_json(
        output / "input-report.json",
        {
            "counts": counts,
            "files": inventory,
            "input_signature": signature,
            "policy": "Pure abstract first; quarantine conflicting identities; abstracts only; no graph access",
        },
    )
    with (output / "conflicts.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "value", "reason"])
        w.writerows(db.execute("SELECT * FROM conflicts ORDER BY name,value"))
    db.execute("INSERT INTO meta VALUES ('inputs',?)", (signature,))
    db.commit()


def write_progress(db, output, start, processed):
    completed = db.execute("SELECT count(*) FROM results").fetchone()[0]
    total = db.execute("SELECT count(*) FROM selected").fetchone()[0]
    elapsed = time.time() - start
    progress = {
        "status": "complete" if completed == total else "running",
        "completed": completed,
        "total": total,
        "this_process_records": processed,
        "this_process_seconds": elapsed,
        "seconds_per_record": elapsed / processed if processed else None,
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "graph_writes": False,
    }
    atomic_json(output / "progress.json", progress)
    print(json.dumps(progress), flush=True)


class MiniLMIndex:
    def __init__(self, model, topics, identity, directory):
        import numpy as np

        self.np = np
        self.model = model
        self.topics = topics
        self.identity = identity
        self.queries = {}
        path = directory / "topic-vectors.npy"
        meta = directory / "topic-vectors.json"
        if path.exists() and meta.exists():
            info = json.loads(meta.read_text())
            if info["identity"] != identity or info["sha256"] != digest(path):
                raise ValueError("Topic embedding cache mismatch")
            self.vectors = np.load(path, allow_pickle=False)
        else:
            self.vectors = model.encode(
                [t.name + "\n" + t.description for t in topics],
                batch_size=32,
                normalize_embeddings=True,
                show_progress_bar=True,
            )
            np.save(path, self.vectors, allow_pickle=False)
            atomic_json(meta, {"identity": identity, "sha256": digest(path)})
        if (
            self.vectors.shape != (len(topics), 384)
            or not np.isfinite(self.vectors).all()
        ):
            raise ValueError("Invalid topic embeddings")

    def prime(self, texts):
        texts = list(dict.fromkeys(texts))
        vectors = self.model.encode(
            texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
        )
        self.queries = dict(zip(texts, vectors))

    def ranked(self, text, limit=5):
        from ricgraph_topics.embeddings import TopicScore

        scores = self.vectors @ self.queries[text]
        order = self.np.argsort(-scores, kind="stable")[:limit]
        return tuple(TopicScore(self.topics[i].id, float(scores[i])) for i in order)


def main():
    parser = argparse.ArgumentParser(
        description="Classify Ricgraph harvest abstracts locally with MiniLM."
    )
    parser.add_argument(
        "--pure",
        type=Path,
        action="append",
        default=[],
        metavar="CSV",
        help="Pure abstract CSV (repeatable)",
    )
    parser.add_argument(
        "--openalex",
        type=Path,
        action="append",
        default=[],
        metavar="CSV",
        help="OpenAlex abstract CSV (repeatable)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Run directory, reused to resume the same input",
    )
    parser.add_argument(
        "--offline", action="store_true", help="Require a previously downloaded model"
    )
    args = parser.parse_args()
    sources = [
        (source, path.resolve())
        for source, paths in (("pure", args.pure), ("openalex", args.openalex))
        for path in paths
    ]
    if not sources:
        parser.error("Supply --pure or --openalex with a harvest CSV")
    output = args.output.resolve()
    if any(path.parent == output for _, path in sources):
        parser.error("Keep input CSVs outside the output directory")
    if (
        output.exists()
        and any(output.iterdir())
        and not (output / "state.sqlite").is_file()
    ):
        parser.error("Choose an empty output directory or an existing MiniLM run")
    output.mkdir(parents=True, exist_ok=True)
    import fcntl

    lock = (output / "run.lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    db = sqlite3.connect(output / "state.sqlite")
    db.execute("PRAGMA journal_mode=WAL")
    prepare(db, sources, output)
    print("INPUT_PREPARED", flush=True)
    total = db.execute("SELECT COUNT(*) FROM selected").fetchone()[0]
    catalog_path = Path(__file__).with_name("data") / "openalex-topics.jsonl"
    model_id = "sentence-transformers/all-MiniLM-L6-v2"
    revision = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
    manifest = {
        "model": model_id,
        "revision": revision,
        "catalog_sha256": digest(catalog_path),
    }
    import torch

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    from sentence_transformers import SentenceTransformer
    from ricgraph_topics.catalog import load_catalog, fingerprint
    from ricgraph_topics.classifier import Classifier, split_sentences
    from ricgraph_topics.transfer_inputs import InputRecord

    topics = load_catalog(catalog_path)
    names = {t.id: t.name for t in topics}
    model = SentenceTransformer(
        model_id,
        revision=revision,
        device="cpu",
        local_files_only=args.offline,
        trust_remote_code=False,
    )
    print("MODEL_LOADED_BUILDING_TOPIC_INDEX", flush=True)
    identity = fingerprint(
        {
            "assets": manifest,
            "text_format": "name-newline-description-v1",
            "model_max_seq_length": model.max_seq_length,
            "normalize": True,
            "dtype": "float32",
        }
    )
    index = MiniLMIndex(model, topics, identity, output)
    classifier = Classifier(index, None, max_topics=4, weights=(0.8, 0.6, 0.0))
    print("TOPIC_INDEX_READY_CLASSIFYING", flush=True)
    pipeline = classifier.pipeline_fingerprint
    if db.execute(
        "SELECT count(*) FROM results WHERE pipeline!=?", (pipeline,)
    ).fetchone()[0]:
        raise ValueError("Checkpoint pipeline mismatch")
    atomic_json(
        output / "method.json",
        {
            "model": manifest["model"],
            "revision": manifest["revision"],
            "catalog_count": len(topics),
            "pipeline": pipeline,
            "method": "original-fusion-v1",
            "llm": False,
            "max_topics": 4,
            "weights": [0.8, 0.6, 0],
            "score": "weighted cosine similarity, not a probability",
            "model_max_seq_length": model.max_seq_length,
            "graph_writes": False,
            "local_files_only": args.offline,
        },
    )
    start = time.time()
    processed = 0
    pending = db.execute(
        """SELECT s.* FROM selected s LEFT JOIN results r USING(name,value) WHERE r.name IS NULL ORDER BY s.name,s.value"""
    )
    for name, value, category, source, abstract, path, rownum in pending:
        tick = time.time()
        record = InputRecord(name, value, category, source, "", abstract)
        index.prime([abstract, *split_sentences(abstract)])
        result = classifier.classify(record)
        elapsed = time.time() - tick
        data = {
            "record": dataclasses.asdict(record),
            "origin": {"path": path, "row": rownum},
            "classification": dataclasses.asdict(result),
            "topics": [{"id": i, "name": names[i]} for i in result.topic_ids],
        }
        db.execute(
            "INSERT INTO results VALUES (?,?,?,?,?)",
            (
                name,
                value,
                pipeline,
                json.dumps(data, ensure_ascii=False, allow_nan=False),
                elapsed,
            ),
        )
        db.commit()
        processed += 1
        completed = db.execute("SELECT count(*) FROM results").fetchone()[0]
        if processed == 1 or processed % 25 == 0 or completed == total:
            write_progress(
                db,
                output,
                start,
                processed,
            )
    with (output / "results.jsonl.tmp").open("w") as f:
        for (data,) in db.execute("SELECT json FROM results ORDER BY name,value"):
            f.write(data + "\n")
    (output / "results.jsonl.tmp").replace(output / "results.jsonl")
    with (output / "review.md").open("w") as f:
        f.write(
            "# MiniLM topic review\n\nFile-only classifications. Scores are similarities, not probabilities. No graph import.\n\n"
        )
        for (raw,) in db.execute(
            "SELECT json FROM results ORDER BY name,value LIMIT 100"
        ):
            data = json.loads(raw)
            record = data["record"]
            f.write(
                "## "
                + record["name"]
                + " "
                + record["value"]
                + "\n\nSource: "
                + record["source"]
                + "; category: "
                + record["category"]
                + "\n\n"
                + record["abstract"]
                + "\n\n"
            )
            for t in data["topics"]:
                f.write("- " + t["name"] + " (" + t["id"] + ")\n")
            f.write("\n")
    write_progress(db, output, start, processed)
    print("FILE_EXPORT_READY", flush=True)


if __name__ == "__main__":
    main()
