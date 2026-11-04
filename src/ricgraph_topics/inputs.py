"""Read declared harvest CSVs with deterministic Pure-first abstract selection."""

import csv
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from .models import AbstractRecord, InputBatch, InputIssue


class InputError(ValueError):
    """The batch cannot be processed unambiguously."""


def _normalize_doi(value: str) -> str:
    value = value.strip()
    if value.lower().startswith("doi:"):
        value = value[4:].strip()
    if value.lower().startswith(("https://", "http://")):
        try:
            url = urlsplit(value)
        except ValueError:
            return ""
        if (
            url.netloc.lower() not in {"doi.org", "dx.doi.org"}
            or url.query
            or url.fragment
        ):
            return ""
        value = unquote(url.path.removeprefix("/"))
    if not re.fullmatch(r"10\.\d{4,9}/\S+", value):
        return ""
    return value.lower()


class _AbstractText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        self.handle_starttag(tag, [])


def _abstract_text(value, source):
    if source == "pure":
        parser = _AbstractText()
        parser.feed(value)
        parser.close()
        value = "".join(parser.parts)
    return " ".join(value.split())


def _read_paths(
    paths: list[Path], source="openalex", skip_conflicts=False, excluded=()
) -> InputBatch:
    records = {}
    conflicts = set(excluded)
    origins = {}
    issues = []
    rows_read = duplicates = 0
    for path in paths:
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, strict=True)
                header = reader.fieldnames or []
                required = {"NAME", "CATEGORY", "VALUE", "ABSTRACT"}
                if not required.issubset(header) or len(header) != len(set(header)):
                    raise InputError(
                        f"{path}: missing required or duplicate CSV columns"
                    )
                for row_number, row in enumerate(reader, start=2):
                    rows_read += 1
                    if None in row or any(value is None for value in row.values()):
                        raise InputError(
                            f"{path}: row {row_number}: inconsistent number of columns"
                        )
                    doi_text = row["VALUE"].strip()
                    abstract = _abstract_text(row["ABSTRACT"], source)
                    category = row["CATEGORY"].strip()
                    doi = _normalize_doi(doi_text)
                    reason = None
                    if row["NAME"].strip() != "DOI":
                        reason = "unsupported_name"
                    elif not doi_text:
                        reason = "missing_doi"
                    elif not doi:
                        reason = "invalid_doi"
                    elif not abstract:
                        reason = "missing_abstract"
                    elif not category:
                        reason = "missing_category"
                    if reason:
                        issues.append(InputIssue(path, row_number, reason))
                        continue
                    if doi in conflicts:
                        issues.append(InputIssue(path, row_number, "conflicting_doi"))
                        continue
                    record = AbstractRecord(doi, category, abstract, source)
                    if doi in records:
                        if record != records[doi]:
                            previous_path, previous_row = origins[doi]
                            if skip_conflicts:
                                conflicts.add(doi)
                                del records[doi]
                                issues.extend(
                                    [
                                        InputIssue(
                                            previous_path,
                                            previous_row,
                                            "conflicting_doi",
                                        ),
                                        InputIssue(path, row_number, "conflicting_doi"),
                                    ]
                                )
                                continue
                            raise InputError(
                                f"DOI conflict for {doi}: {previous_path} row "
                                f"{previous_row} and {path} row {row_number}"
                            )
                        duplicates += 1
                    else:
                        records[doi] = record
                        origins[doi] = (path, row_number)
        except (OSError, UnicodeError, csv.Error) as exc:
            # Do not include parser details that might contain abstract text.
            raise InputError(
                f"{path}: cannot read valid UTF-8 CSV ({type(exc).__name__})"
            ) from exc
    return InputBatch(
        tuple(records.values()),
        tuple(issues),
        rows_read,
        duplicates,
        input_paths=tuple(paths),
        conflicted_dois=tuple(sorted(conflicts)),
    )


def read_abstract_csv(path: Path) -> InputBatch:
    """Validate one CSV. Source provenance must be checked by the caller."""
    return _read_paths([Path(path).resolve()])


def read_manifest(path: Path) -> InputBatch:
    """Validate source before opening CSVs; resolve file paths beside the manifest."""
    path = Path(path).resolve()
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(
            f"{path}: cannot read JSON manifest ({type(exc).__name__})"
        ) from exc
    if not isinstance(manifest, dict):
        raise InputError("manifest must be an object")
    policy = manifest.pop("conflicts", "error")
    if not isinstance(policy, str) or policy not in {"error", "skip"}:
        raise InputError("manifest conflicts must be error or skip")
    if set(manifest) == {"source", "files"}:
        groups = [manifest]
    elif set(manifest) == {"sources"} and isinstance(manifest["sources"], list):
        groups = manifest["sources"]
    else:
        raise InputError("manifest requires source/files or sources")
    declared = {}
    all_paths = []
    for group in groups:
        if not isinstance(group, dict) or set(group) != {"source", "files"}:
            raise InputError("manifest source group requires source and files")
        source = group["source"]
        if not isinstance(source, str) or source not in {"pure", "openalex"}:
            raise InputError("manifest source must be pure or openalex")
        if source in declared:
            raise InputError("manifest contains duplicate source")
        files = group["files"]
        if not isinstance(files, list) or any(
            not isinstance(p, str) or not p.strip() or "\0" in p for p in files
        ):
            raise InputError(
                "manifest files must be a list of nonempty paths without NUL characters"
            )
        paths = [(path.parent / p).resolve() for p in files]
        declared[source] = paths
        all_paths.extend(paths)
    if len(all_paths) != len(set(all_paths)):
        raise InputError("manifest contains duplicate file paths")
    records = {}
    issues = []
    rows_read = duplicates = superseded = 0
    batches = {
        source: _read_paths(
            declared.get(source, []), source, skip_conflicts=policy == "skip"
        )
        for source in ["pure", "openalex"]
    }
    conflicts = set().union(*(set(b.conflicted_dois) for b in batches.values()))
    if conflicts:
        batches = {
            source: _read_paths(declared.get(source, []), source, excluded=conflicts)
            for source in batches
        }
    for source, batch in batches.items():
        rows_read += batch.rows_read
        duplicates += batch.duplicates
        issues.extend(batch.issues)
        for record in batch.records:
            if record.doi in records:
                superseded += 1
            else:
                records[record.doi] = record
    return InputBatch(
        tuple(records.values()),
        tuple(issues),
        rows_read,
        duplicates,
        superseded,
        tuple(all_paths),
        tuple(sorted(conflicts)),
    )
