"""Portable, validated classification results; only selection and decision are editable."""

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import html
import json
import logging
import math
import os
from pathlib import Path
import re
import tempfile

from .catalog import fingerprint
from .identity import topic_value
from .transfer_inputs import InputRecord

SCHEMA = "ricgraph-topics-results/v1"
logger = logging.getLogger(__name__)


def _sealed(data):
    data = deepcopy(data)
    data.pop("integrity", None)
    for row in data["records"]:
        row.pop("selected_topic_ids", None)
        row.pop("decision", None)
    return data


def validate_selection_policy(policy):
    if (
        not isinstance(policy, dict)
        or set(policy) != {"threshold", "max_topics"}
        or type(policy["threshold"]) not in (int, float)
        or not math.isfinite(policy["threshold"])
        or not 0 <= policy["threshold"] <= 1
        or type(policy["max_topics"]) is not int
        or not 1 <= policy["max_topics"] <= 4
    ):
        raise ValueError("Invalid selection policy: threshold must be finite in [0, 1], max_topics an integer in [1, 4]")
    return {**policy, "operator": ">"}


def create_artifact(records, classifier, provenance=None, selection_policy=None):
    policy = (
        validate_selection_policy(selection_policy)
        if selection_policy is not None else None
    )
    provenance = deepcopy(provenance) if provenance is not None else {}
    if policy is not None:
        provenance["selection_policy"] = policy
    data = {
        "schema": SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": deepcopy(classifier.metadata),
        "provenance": provenance,
        "records": [],
    }
    for i, record in enumerate(records, 1):
        logger.info(
            "[%d/%d] Classifying %s %s", i, len(records), record.name, record.value
        )
        prediction = classifier.predict(record.title, record.abstract, record.venue)
        selected = (
            [prediction["candidates"][0]["id"]]
            if prediction["status"] == "classified"
            else []
        )
        if policy is not None:
            selected = [
                c["id"] for c in prediction["candidates"]
                if c["score"] > policy["threshold"]
            ][:policy["max_topics"]]
        data["records"].append(
            {
                "input": asdict(record),
                "prediction": prediction,
                "selected_topic_ids": selected,
                "decision": "include",
            }
        )
    data["integrity"] = fingerprint(_sealed(data))
    validate_artifact(data)
    return data


def validate_artifact(data):
    try:
        if (
            not isinstance(data, dict)
            or set(data)
            != {"schema", "created_at", "model", "provenance", "records", "integrity"}
            or data["schema"] != SCHEMA
        ):
            raise ValueError("Unsupported result schema")
        stamp = datetime.fromisoformat(data["created_at"])
        if stamp.tzinfo != timezone.utc or stamp.isoformat() != data["created_at"]:
            raise ValueError("created_at must be canonical UTC timestamp")
        model = data["model"]
        if not isinstance(model, dict) or any(
            not isinstance(model.get(k), str) or not model[k].strip()
            for k in ("method", "model_digest")
        ):
            raise ValueError("Missing model provenance")
        if not isinstance(data["provenance"], dict) or not isinstance(
            data["records"], list
        ):
            raise ValueError("Invalid result body")
        seen = set()
        catalog = {}
        for row in data["records"]:
            if not isinstance(row, dict) or set(row) != {
                "input",
                "prediction",
                "selected_topic_ids",
                "decision",
            }:
                raise ValueError("Invalid result record")
            record = InputRecord(**row["input"])
            key = (record.name, record.value)
            if key in seen:
                raise ValueError("Duplicate target identity")
            seen.add(key)
            prediction = row["prediction"]
            if not isinstance(prediction, dict) or set(prediction) != {
                "status",
                "candidates",
                "truncated",
            }:
                raise ValueError("Invalid prediction")
            if (
                prediction["status"] not in ("classified", "not_classifiable")
                or type(prediction["truncated"]) is not bool
            ):
                raise ValueError("Invalid classification status")
            candidates = prediction["candidates"]
            if (
                not isinstance(candidates, list)
                or len(candidates) > 4
                or bool(candidates) != (prediction["status"] == "classified")
            ):
                raise ValueError("Invalid candidates for status")
            ids = []
            scores = []
            for candidate in candidates:
                if not isinstance(candidate, dict) or set(candidate) != {
                    "id",
                    "name",
                    "description",
                    "score",
                }:
                    raise ValueError("Invalid candidate fields")
                topic_value(candidate["id"])
                if any(
                    not isinstance(candidate[k], str) or not candidate[k].strip()
                    for k in ("name", "description")
                ):
                    raise ValueError("Invalid topic description")
                score = candidate["score"]
                if (
                    type(score) not in (int, float)
                    or not math.isfinite(score)
                    or not 0 <= score <= 1
                ):
                    raise ValueError("Invalid topic probability")
                ids.append(candidate["id"])
                scores.append(score)
                descriptor = (candidate["name"], candidate["description"])
                if (
                    candidate["id"] in catalog
                    and catalog[candidate["id"]] != descriptor
                ):
                    raise ValueError("Conflicting topic descriptions")
                catalog[candidate["id"]] = descriptor
            if (
                len(ids) != len(set(ids))
                or scores != sorted(scores, reverse=True)
                or sum(scores) > 1.000001
            ):
                raise ValueError("Invalid candidate ranking")
            selection = row["selected_topic_ids"]
            if (
                not isinstance(selection, list)
                or any(not isinstance(x, str) or x not in ids for x in selection)
                or len(selection) != len(set(selection))
            ):
                raise ValueError("Selection must be a unique subset of candidates")
            if row["decision"] not in ("include", "skip"):
                raise ValueError("Invalid review decision")
        if data["integrity"] != fingerprint(_sealed(data)):
            raise ValueError(
                "Result integrity mismatch: only decision/selected_topic_ids may change"
            )
    except (TypeError, KeyError, OverflowError, AttributeError) as exc:
        raise ValueError("Malformed result file") from exc
    return data


def _unique_object(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("Duplicate JSON key")
        obj[k] = v
    return obj


def read_artifact(path):
    def invalid_constant(value):
        raise ValueError("Nonfinite JSON number")

    return validate_artifact(
        json.loads(
            Path(path).read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=invalid_constant,
        )
    )


def _text(value):
    return re.sub(r"([\\`*_[\]{}|])", r"\\\1", html.escape(str(value), quote=False))


def render_review(data):
    validate_artifact(data)
    policy = data["provenance"].get("selection_policy")
    selection_text = (
        f"Automatic selection at export: score > {policy['threshold']:g}, at most {policy['max_topics']} topics; no topic above the threshold means an empty selection. The selection below may have been edited manually afterward."
        if policy is not None else
        "Only the primary topic was selected at export; the selection below may have been edited manually afterward."
    )
    lines = [
        "# Topics for review",
        "",
        f"Date: {data['created_at']}",
        f"Method: {_text(data['model']['method'])}",
        "",
        "This report is a read-only view. Before importing, edit only `decision` (include/skip) and `selected_topic_ids` in the JSON file. Edits to this Markdown file are not imported.",
        "",
        selection_text + " Candidates are alternative primary topics; their probabilities are not independent relevance scores. An empty selection with include removes existing add-on topics at import; skip leaves the item unchanged.",
        "",
    ]
    for n, row in enumerate(data["records"], 1):
        r = row["input"]
        prediction = row["prediction"]
        lines += [
            f"## {n}. {_text(r['title'] or r['value'])}",
            "",
            f"Identity: {_text(r['name'])}: {_text(r['value'])}; type: {_text(r['category'])}; source: {_text(r['source'])}.",
            f"Decision: {row['decision']}; status: {prediction['status']}; text truncated: {prediction['truncated']}.",
            "",
            _text(r["abstract"])
            or "*No description available; only the title was used.*",
            "",
            "| Selected | Topic | Primary-topic probability |",
            "|---|---|---:|",
        ]
        for c in prediction["candidates"]:
            lines.append(
                f"| {'Yes' if c['id'] in row['selected_topic_ids'] else 'No'} | {_text(c['name'])} ({c['id']}) | {c['score']:.6f} |"
            )
        lines.append("")
    return "\n".join(lines)


def _write_new(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        # Atomic publication AND exclusive creation, including concurrent exporters.
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def export_classifications(
    records, classifier, output, review=None, provenance=None, protected_paths=(),
    selection_policy=None,
):
    output = Path(output).absolute()
    review = Path(review).absolute() if review else output.with_suffix(".md")
    if output.resolve() == review.resolve():
        raise ValueError("Result and review paths must differ")
    protected = {Path(p).resolve() for p in protected_paths}
    for p in (output, review):
        if p.resolve() in protected:
            raise ValueError("Output overlaps an input")
        if os.path.lexists(p):
            raise FileExistsError(f"Output already exists: {p}")
    data = create_artifact(records, classifier, provenance, selection_policy)
    _write_new(
        output, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    _write_new(review, render_review(data))
    return data
