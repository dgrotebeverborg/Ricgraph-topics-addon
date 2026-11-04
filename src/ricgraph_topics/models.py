"""Validated input and diagnostics shared by the add-on's processing stages."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AbstractRecord:
    doi: str
    category: str
    abstract: str
    source: str = "openalex"


@dataclass(frozen=True)
class InputIssue:
    path: Path
    row: int
    reason: str


@dataclass(frozen=True)
class InputBatch:
    records: tuple[AbstractRecord, ...]
    issues: tuple[InputIssue, ...]
    rows_read: int
    duplicates: int
    superseded: int = 0
    input_paths: tuple[Path, ...] = ()
    conflicted_dois: tuple[str, ...] = ()
