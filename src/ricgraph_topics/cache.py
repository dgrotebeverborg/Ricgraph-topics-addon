"""SQLite cache of classifications, separate from graph commit status."""

from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
from .classifier import Classification, TopicEvidence, LLMMatch
from .embeddings import TopicScore
from .identity import topic_value


class ClassificationCache:
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, timeout=30)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS classifications (doi TEXT NOT NULL,fingerprint TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(doi,fingerprint))"
        )
        self.connection.commit()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.connection.close()

    def get(self, doi, fingerprint):
        row = self.connection.execute(
            "SELECT payload FROM classifications WHERE doi=? AND fingerprint=?",
            (doi, fingerprint),
        ).fetchone()
        if row is None:
            return None
        try:
            data = json.loads(row[0])
            ids = data["topic_ids"]
            if (
                data["fingerprint"] != fingerprint
                or not isinstance(ids, list)
                or len(ids) != len(set(ids))
            ):
                return None
            for ident in ids:
                topic_value(ident)
            return Classification(
                tuple(ids),
                data["model_digest"],
                fingerprint,
                data["method"],
                tuple(
                    TopicEvidence(
                        **dict(e, sentence_indices=tuple(e["sentence_indices"]))
                    )
                    for e in data.get("evidence", [])
                ),
                tuple(
                    LLMMatch(m["term"], tuple(TopicScore(**s) for s in m["matches"]))
                    for m in data.get("llm_matches", [])
                ),
            )
        except (ValueError, KeyError, TypeError):
            return None

    def put(self, doi, result):
        payload = json.dumps(asdict(result), ensure_ascii=False, allow_nan=False)
        with self.connection:
            self.connection.execute(
                "INSERT INTO classifications VALUES(?,?,?) ON CONFLICT(doi,fingerprint) DO UPDATE SET payload=excluded.payload",
                (doi, result.fingerprint, payload),
            )
