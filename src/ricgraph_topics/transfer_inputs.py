"""Explicit, source-aware input for file-first classification (no graph access)."""

import csv
from dataclasses import dataclass
import json
from pathlib import Path

from .identity import normalize_target
from .inputs import _abstract_text


@dataclass(frozen=True)
class InputRecord:
    name: str
    value: str
    category: str
    source: str
    title: str
    abstract: str
    venue: str = ""
    url: str = ""

    def __post_init__(self):
        if any(not isinstance(v, str) or "\0" in v for v in vars(self).values()):
            raise ValueError("Record fields must be strings without NUL")
        if normalize_target(self.name, self.value) != self.value:
            raise ValueError("Record identity must be canonical")
        if self.source not in {"pure", "openalex"} or not self.category.strip():
            raise ValueError("Invalid source or category")
        if self.name == "PURE_ID_PRESS_MEDIA" and self.category != "press media":
            raise ValueError("Media identifier requires press media category")
        if self.category in {"person", "organization", "topic"}:
            raise ValueError("Only research output categories are supported")


@dataclass(frozen=True)
class TransferBatch:
    records: tuple[InputRecord, ...]
    input_paths: tuple[Path, ...]
    rows_read: int
    superseded: int


def read_transfer_manifest(path):
    path = Path(path).resolve()
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"schema", "sources"}
        or manifest["schema"] != "ricgraph-topics-input/v1"
    ):
        raise ValueError("Expected ricgraph-topics-input/v1 manifest")
    groups = manifest["sources"]
    if not isinstance(groups, list) or not groups:
        raise ValueError("Manifest requires at least one source")
    seen_sources = set()
    paths = [path]
    by_source = {}
    rows_read = 0
    for group in groups:
        if not isinstance(group, dict) or set(group) != {
            "source",
            "files",
            "metadata_files",
        }:
            raise ValueError("Source requires source, files and metadata_files")
        source = group["source"]
        if (
            not isinstance(source, str)
            or source not in {"pure", "openalex"}
            or source in seen_sources
        ):
            raise ValueError("Invalid or duplicate source")
        seen_sources.add(source)
        items = {}
        for field in ("files", "metadata_files"):
            if not isinstance(group[field], list):
                raise ValueError("Expected list of CSV paths")
            for name in group[field]:
                if not isinstance(name, str) or not name.strip() or "\0" in name:
                    raise ValueError("Invalid CSV path")
                csv_path = (path.parent / name).resolve()
                if csv_path in paths:
                    raise ValueError("Duplicate input path")
                paths.append(csv_path)
                with csv_path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.DictReader(stream, strict=True)
                    required = {
                        "NAME",
                        "VALUE",
                        "CATEGORY",
                        "ABSTRACT" if field == "files" else "TITLE",
                    }
                    headers = reader.fieldnames or []
                    if not required.issubset(headers) or len(headers) != len(
                        set(headers)
                    ):
                        raise ValueError("Missing or duplicate CSV columns")
                    for row in reader:
                        rows_read += 1
                        if None in row or any(v is None for v in row.values()):
                            raise ValueError("Inconsistent CSV columns")
                        kind = row["NAME"].strip()
                        value = normalize_target(kind, row["VALUE"].strip())
                        key = (kind, value)
                        category = row["CATEGORY"].strip()
                        data = {"category": category}
                        if field == "files":
                            data["abstract"] = _abstract_text(row["ABSTRACT"], source)
                        else:
                            data.update(
                                title=_abstract_text(row["TITLE"], source),
                                venue=row.get("VENUE", "").strip(),
                                url=row.get("URL_MAIN", "").strip(),
                            )
                        item = items.setdefault(key, {})
                        for k, v in data.items():
                            if k in item and item[k] != v:
                                raise ValueError(
                                    f"Input conflict for {kind} {value}: {k}"
                                )
                            item[k] = v
        by_source[source] = {
            key: InputRecord(
                key[0],
                key[1],
                data["category"],
                source,
                data.get("title", ""),
                data.get("abstract", ""),
                data.get("venue", ""),
                data.get("url", ""),
            )
            for key, data in items.items()
        }
    selected = {}
    superseded = 0
    # Prefer a Pure abstract, then an OA abstract, then Pure title-only metadata.
    for source in ("pure", "openalex"):
        for key, record in by_source.get(source, {}).items():
            prior = selected.get(key)
            if prior is not None:
                superseded += 1
                if prior.abstract or (prior.title and not record.abstract):
                    continue
            selected[key] = record
    return TransferBatch(
        tuple(selected[k] for k in sorted(selected)),
        tuple(paths),
        rows_read,
        superseded,
    )
