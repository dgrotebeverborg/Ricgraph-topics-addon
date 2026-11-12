"""Ricgraph 3.5 stable composite keys."""

import re


def ricgraph_key(name, value):
    return value.replace("|", "_").lower() + "|" + name.replace("|", "_").lower()


def topic_value(topic_id):
    if not isinstance(topic_id, str) or not re.fullmatch(
        r"https://openalex.org/T[0-9]+", topic_id
    ):
        raise ValueError("Invalid OpenAlex topic ID")
    return topic_id.rsplit("/", 1)[1]


SUPPORTED_TARGET_NAMES = ('DOI', 'PURE_ID_RESOUT', 'PURE_ID_PRESS_MEDIA')


def normalize_target(name, value):
    """Validate an explicit identity; never resolve aliases across graph nodes."""
    from uuid import UUID
    from .inputs import _normalize_doi

    if name not in SUPPORTED_TARGET_NAMES or not isinstance(value, str):
        raise ValueError('Unsupported target identity')
    if name == 'DOI':
        normalized = _normalize_doi(value)
        if not normalized:
            raise ValueError('Invalid DOI')
        return normalized
    try:
        return str(UUID(value.strip()))
    except ValueError as exc:
        raise ValueError('Invalid Pure UUID') from exc
