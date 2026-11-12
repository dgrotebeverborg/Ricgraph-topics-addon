"""Import reviewed classification artifacts without loading or calling a model."""

from dataclasses import dataclass
import logging

from .artifacts import validate_artifact
from .catalog import Topic, fingerprint
from .graph import StaleState
from .transfer_inputs import InputRecord

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ImportedClassification:
    topic_ids: tuple[str, ...]
    fingerprint: str
    method: str
    model_digest: str
    artifact_created_at: str
    artifact_digest: str


def artifact_topics(data):
    validate_artifact(data)
    topics = {}
    for row in data["records"]:
        for c in row["prediction"]["candidates"]:
            topics[c["id"]] = Topic(c["id"], c["name"], c["description"])
    return tuple(topics.values())


def import_results(data, store, dry_run=False):
    validate_artifact(data)
    digest = fingerprint(data)
    report = dict(
        status="validation_only" if dry_run else "complete",
        dry_run=dry_run,
        read=0,
        skipped=0,
        unchanged=0,
        source_protected=0,
        written=0,
        would_write=0,
        failed=0,
        errors=[],
        artifact_digest=digest,
    )
    schema_ready = False
    for i, row in enumerate(data["records"], 1):
        report["read"] += 1
        record = InputRecord(**row["input"])
        logger.info("[%d/%d] %s %s", i, len(data["records"]), record.name, record.value)
        if row["decision"] == "skip":
            report["skipped"] += 1
            continue
        try:
            store.validate_target(
                record.value, name=record.name, category=record.category
            )
            state = store.get_state(record.value, name=record.name)
            if (
                state is not None
                and state.source == "pure"
                and record.source == "openalex"
            ):
                report["source_protected"] += 1
                continue
            if state is not None and state.artifact_created_at > data["created_at"]:
                raise StaleState("A newer artifact was already imported")
            result = ImportedClassification(
                tuple(row["selected_topic_ids"]),
                fingerprint(
                    {
                        "input": row["input"],
                        "prediction": row["prediction"],
                        "model": data["model"],
                        "selected": row["selected_topic_ids"],
                    }
                ),
                data["model"]["method"],
                data["model"]["model_digest"],
                data["created_at"],
                digest,
            )
            if (
                state is not None
                and state.fingerprint == result.fingerprint
                and state.materialized
                and state.artifact_digest == digest
            ):
                report["unchanged"] += 1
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
            report["errors"].append(
                {
                    "name": record.name,
                    "value": record.value,
                    "error_type": type(exc).__name__,
                }
            )
            logger.error(
                "Import mislukt: %s %s (%s)",
                record.name,
                record.value,
                type(exc).__name__,
            )
    if report["failed"]:
        report["status"] = "partial_failure"
    return report
