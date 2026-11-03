"""Resume per publication using graph truth and reusable classification results."""

from dataclasses import asdict, dataclass, field
import time
from .catalog import fingerprint
from .graph import StaleState


@dataclass
class RunReport:
    read: int = 0
    unchanged: int = 0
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
        try:
            state = store.get_state(record.doi)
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
                continue
            result = None if reprocess else cache.get(record.doi, expected)
            if result is not None:
                report.cache_hits += 1
            else:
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
        except Exception as exc:
            report.failed += 1
            if isinstance(exc, StaleState):
                report.conflicts += 1
            # Do not serialize arbitrary remote errors or input texts into normal reports.
            report.errors.append({"doi": record.doi, "error_type": type(exc).__name__})
    report.seconds = round(time.monotonic() - start, 3)
    return report
