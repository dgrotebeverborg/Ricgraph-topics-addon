"""Content-addressed candidate cache and cosine ranking; scores are not probabilities."""

from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile

from .catalog import fingerprint


class EmbeddingError(ValueError):
    pass


@dataclass(frozen=True)
class TopicScore:
    topic_id: str
    score: float


def normalize(vectors, count, dimension=None):
    if not isinstance(vectors, list) or len(vectors) != count:
        raise EmbeddingError("Wrong embedding row count")
    result = []
    for row in vectors:
        if (
            not isinstance(row, list)
            or not row
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in row)
        ):
            raise EmbeddingError("Invalid embedding values")
        if dimension is None:
            dimension = len(row)
        if len(row) != dimension:
            raise EmbeddingError("Wrong embedding dimension")
        length = math.sqrt(sum(x * x for x in row))
        if not math.isfinite(length) or length == 0:
            raise EmbeddingError("Zero or invalid embedding norm")
        result.append([x / length for x in row])
    return result


class CandidateIndex:
    def __init__(self, topics, embedder, cache_path, batch_size=32, lazy=False):
        if not topics or len({t.id for t in topics}) != len(topics):
            raise EmbeddingError("Empty or duplicate catalog")
        if type(batch_size) is not int or batch_size < 1:
            raise EmbeddingError("Invalid batch size")
        self.topics = tuple(topics)
        self.embedder = embedder
        self.document_prefix = getattr(embedder, "document_prefix", "")
        self.query_prefix = getattr(embedder, "query_prefix", "")
        self.identity = fingerprint(
            {
                "catalog": [asdict(t) for t in topics],
                "embedding": embedder.identity,
                "text_format": "name-newline-description-v1",
                "document_prefix": self.document_prefix,
                "query_prefix": self.query_prefix,
            }
        )
        self._cache_path = Path(cache_path)
        self._batch_size = batch_size
        self.vectors = None
        if not lazy:
            self._load_vectors()

    def _load_vectors(self):
        if self.vectors is not None:
            return
        path = self._cache_path
        batch_size = self._batch_size
        topics = self.topics
        embedder = self.embedder
        embedder.verify()
        try:
            data = json.loads(path.read_text())
            if data.get("identity") == self.identity and data.get(
                "checksum"
            ) == fingerprint(data["vectors"]):
                self.vectors = normalize(data["vectors"], len(topics))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        if self.vectors is None:
            vectors = []
            for start in range(0, len(topics), batch_size):
                texts = [
                    self.document_prefix + t.name + "\n" + t.description
                    for t in topics[start : start + batch_size]
                ]
                vectors.extend(normalize(embedder.embed(texts), len(texts)))
            self.vectors = normalize(vectors, len(topics))
            embedder.verify()
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", dir=path.parent, delete=False
                ) as stream:
                    temporary = Path(stream.name)
                    json.dump(
                        {
                            "identity": self.identity,
                            "checksum": fingerprint(self.vectors),
                            "vectors": self.vectors,
                        },
                        stream,
                        allow_nan=False,
                    )
                os.replace(temporary, path)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)

    def ranked(self, abstract, limit=5):
        if type(limit) is not int or limit < 1:
            raise EmbeddingError("Invalid candidate limit")
        self._load_vectors()
        self.embedder.verify()
        query = normalize(
            self.embedder.embed([self.query_prefix + abstract]), 1, len(self.vectors[0])
        )[0]
        ranked = sorted(
            range(len(self.topics)),
            key=lambda i: (-sum(a * b for a, b in zip(query, self.vectors[i])), i),
        )
        return tuple(
            TopicScore(
                self.topics[i].id, sum(a * b for a, b in zip(query, self.vectors[i]))
            )
            for i in ranked[:limit]
        )

    def candidates(self, abstract, limit=20):
        by_id = {topic.id: topic for topic in self.topics}
        return tuple(by_id[item.topic_id] for item in self.ranked(abstract, limit))
