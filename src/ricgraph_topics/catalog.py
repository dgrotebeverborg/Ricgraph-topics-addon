"""Read the official OpenAlex topic JSONL snapshot without silently merging IDs."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re


class CatalogError(ValueError):
    pass


@dataclass(frozen=True)
class Topic:
    id: str
    name: str
    description: str


def fingerprint(value) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def load_catalog(path: Path) -> tuple[Topic, ...]:
    result = []
    seen = set()
    try:
        with Path(path).open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise CatalogError(f"Invalid topic at line {number}")
                ident = row.get("id")
                name = row.get("display_name")
                description = row.get("description")
                if (
                    not isinstance(ident, str)
                    or not re.fullmatch(r"https://openalex.org/T[0-9]+", ident)
                    or not isinstance(name, str)
                    or not name.strip()
                    or not isinstance(description, str)
                    or not description.strip()
                    or ident in seen
                ):
                    raise CatalogError(f"Invalid or duplicate topic at line {number}")
                seen.add(ident)
                result.append(Topic(ident, name.strip(), description.strip()))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Cannot read topic catalog ({type(exc).__name__})") from exc
    if not result:
        raise CatalogError("Empty topic catalog")
    return tuple(result)
