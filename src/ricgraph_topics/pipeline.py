"""Resume per publication using graph truth and reusable classification results."""

from dataclasses import asdict, dataclass, field
import time
import logging
from .catalog import fingerprint
from .graph import StaleState


logger = logging.getLogger(__name__)


@dataclass
class RunReport:
    read: int = 0
    unchanged: int = 0
    source_protected: int = 0
    succeeded: int = 0
    failed: int = 0
    conflicts: int = 0
    cache_hits: int = 0
    model_calls: int = 0
    classification_calls: int = 0
    seconds: float = 0.0
    pipeline_identity: str = ""
    errors: list = field(default_factory=list)


def run_pipeline(records, classifier, store, cache, reprocess=False):
    start = time.monotonic()
    report = RunReport(pipeline_identity=classifier.pipeline_fingerprint)
    for record in records:
        report.read += 1
        logger.info(
            "[%d/%d] Start DOI %s (bron: %s)",
            report.read,
            len(records),
            record.doi,
            record.source,
        )
        try:
            state = store.get_state(record.doi)
            if (
                state is not None
                and state.source == "pure"
                and record.source == "openalex"
            ):
                report.source_protected += 1
                logger.info(
                    "Pure-resultaat behouden: %s (invoer: OpenAlex)", record.doi
                )
                continue
            expected = fingerprint(
                {"record": asdict(record), "pipeline": classifier.pipeline_fingerprint}
            )
            if (
                not reprocess
                and state is not None
                and state.fingerprint == expected
                and state.materialized
            ):
                report.unchanged += 1
                logger.info("Ongewijzigd: %s", record.doi)
                continue
            result = None if reprocess else cache.get(record.doi, expected)
            if result is not None:
                report.cache_hits += 1
                logger.info("Classificatie uit cache: %s", record.doi)
            else:
                logger.info("Classificeren: %s", record.doi)
                before = getattr(classifier.model, "chat_calls", 0)
                report.classification_calls += 1
                try:
                    result = classifier.classify(record)
                finally:
                    report.model_calls += (
                        getattr(classifier.model, "chat_calls", 0) - before
                    )
                if result.fingerprint != expected:
                    raise ValueError("Classifier changed during run")
                cache.put(record.doi, result)
            store.replace_topics(record, result, state)
            report.succeeded += 1
            logger.info("Opgeslagen: %s (%d topics)", record.doi, len(result.topic_ids))
        except Exception as exc:
            report.failed += 1
            logger.error("Mislukt: %s (%s)", record.doi, type(exc).__name__)
            if isinstance(exc, StaleState):
                report.conflicts += 1
            # Do not serialize arbitrary remote errors or input texts into normal reports.
            report.errors.append({"doi": record.doi, "error_type": type(exc).__name__})
    report.seconds = round(time.monotonic() - start, 3)
    return report
