"""Validate a completed MiniLM export, then import its links without loading a model."""

from dataclasses import asdict
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import re
from pathlib import Path
import tempfile

from .catalog import fingerprint, load_catalog
from .graph import GraphError, GraphStore
from .identity import ricgraph_key
from .transfer import ImportedClassification
from .transfer_inputs import InputRecord


def validate_row(data, topics, pipeline):
    record = InputRecord(**data["record"])
    result = data["classification"]
    ids = result["topic_ids"]
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 4
        or any(not isinstance(i, str) or i not in topics for i in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("Invalid MiniLM topic IDs")
    if (
        result["method"] != "original-fusion-v1"
        or result["llm_matches"]
        or result["model_digest"] is not None
    ):
        raise ValueError("Unexpected MiniLM classification method")
    if result["fingerprint"] != fingerprint(
        {"record": asdict(record), "pipeline": pipeline}
    ):
        raise ValueError("Record and pipeline fingerprint mismatch")
    if data["topics"] != [{"id": i, "name": topics[i].name} for i in ids]:
        raise ValueError("Topic labels do not match the catalog")
    if ids != [entry["topic_id"] for entry in result["evidence"][:4]]:
        raise ValueError("Selected topics do not match the ranked evidence")
    return record, ids, result["fingerprint"]


def import_minilm(path, ini, dry_run):
    lock_path = path.parent / "run.lock"
    if lock_path.exists():
        with lock_path.open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            return import_export(path, ini, dry_run)
    return import_export(path, ini, dry_run)


def import_export(path, ini, dry_run):
    directory = path.parent
    method = json.loads((directory / "method.json").read_text())
    progress = json.loads((directory / "progress.json").read_text())
    if (
        not isinstance(method, dict)
        or method.get("model") != "sentence-transformers/all-MiniLM-L6-v2"
        or method.get("method") != "original-fusion-v1"
        or method.get("llm") is not False
    ):
        raise ValueError("Expected a MiniLM method.json")
    pipeline = method.get("pipeline")
    if not isinstance(pipeline, str) or not re.fullmatch(r"[a-f0-9]{64}", pipeline):
        raise ValueError("Missing MiniLM pipeline fingerprint")
    if (
        not isinstance(progress, dict)
        or progress.get("status") != "complete"
        or type(progress.get("completed")) is not int
        or progress["completed"] != progress.get("total")
    ):
        raise ValueError("Expected a completed MiniLM run")
    updated_at = progress.get("updated_at")
    if not isinstance(updated_at, str):
        raise ValueError("Missing MiniLM export timestamp")
    stamp = datetime.fromisoformat(updated_at)
    if stamp.tzinfo is None:
        raise ValueError("Expected an export date with timezone")
    created_at = stamp.astimezone(timezone.utc).isoformat()
    catalog = load_catalog(Path(__file__).with_name("data") / "openalex-topics.jsonl")
    topics = {topic.id: topic for topic in catalog}
    seen = set()
    digest = hashlib.sha256()
    # Stage validated data before opening Neo4j. Later changes to the input file
    # cannot change what is written, and a bad last row cannot cause partial writes.
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as plan:
        with path.open("rb") as source:
            for number, line in enumerate(source, 1):
                digest.update(line)
                try:
                    record, ids, row_digest = validate_row(
                        json.loads(line), topics, pipeline
                    )
                    key = ricgraph_key(record.name, record.value)
                    if key in seen:
                        raise ValueError("Duplicate Ricgraph target")
                    seen.add(key)
                    plan.write(
                        json.dumps(
                            [
                                record.name,
                                record.value,
                                record.category,
                                record.source,
                                ids,
                                row_digest,
                            ]
                        )
                        + "\n"
                    )
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Invalid MiniLM result at line {number}: {exc}"
                    ) from exc
        if len(seen) != progress["completed"]:
            raise ValueError("Result count differs from the completed run")
        plan.seek(0)
        store = GraphStore.from_ini(ini, catalog)
        try:
            return apply_plan(
                plan, store, digest.hexdigest(), created_at, pipeline, dry_run
            )
        finally:
            store.close()


def apply_plan(plan, store, artifact_digest, created_at, pipeline, dry_run):
    report = dict(
        dry_run=dry_run,
        read=0,
        would_write=0,
        written=0,
        unchanged=0,
        withheld=0,
        failed=0,
        issues=[],
    )
    schema_ready = False
    for line in plan:
        name, value, category, source, ids, row_digest = json.loads(line)
        record = InputRecord(name, value, category, source, "", "")
        report["read"] += 1
        try:
            try:
                store.validate_target(value, name=name, category=category)
            except GraphError as exc:
                report["withheld"] += 1
                report["issues"].append(dict(name=name, value=value, reason=str(exc)))
                continue
            state = store.get_state(value, name=name)
            result = ImportedClassification(
                tuple(ids),
                fingerprint([row_digest, ids]),
                "original-fusion-v1",
                pipeline,
                created_at,
                artifact_digest,
            )
            if state is not None:
                if (
                    state.fingerprint == result.fingerprint
                    and set(state.topic_ids) == set(ids)
                    and state.source == source
                    and state.materialized
                ):
                    report["unchanged"] += 1
                    continue
                reason = None
                if state.method != result.method:
                    reason = "Existing classification uses a different method"
                elif state.source == "pure" and source == "openalex":
                    reason = "Cannot replace higher-priority Pure abstract"
                elif state.artifact_created_at and datetime.fromisoformat(
                    state.artifact_created_at
                ) > datetime.fromisoformat(created_at):
                    reason = "Older export cannot replace a newer classification"
                if reason:
                    report["withheld"] += 1
                    report["issues"].append(dict(name=name, value=value, reason=reason))
                    continue
            if dry_run:
                report["would_write"] += 1
                continue
            if not schema_ready:
                store.ensure_schema()
                schema_ready = True
            store.replace_topics(record, result, state)
            report["written"] += 1
        except Exception as exc:
            report["failed"] += 1
            report["issues"].append(
                dict(name=name, value=value, reason=type(exc).__name__)
            )
    return report
