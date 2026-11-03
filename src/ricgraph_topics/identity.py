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
