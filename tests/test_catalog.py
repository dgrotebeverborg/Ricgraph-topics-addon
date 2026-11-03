import json
import pytest


def test_catalog_rejects_duplicate_and_invalid_ids(tmp_path):
    from ricgraph_topics.catalog import load_catalog, CatalogError

    p = tmp_path / "topics.jsonl"
    row = {
        "id": "https://openalex.org/T1",
        "display_name": "Water",
        "description": "Research",
    }
    p.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n")
    with pytest.raises(CatalogError):
        load_catalog(p)
    p.write_text(json.dumps(dict(row, id="made-up")))
    with pytest.raises(CatalogError):
        load_catalog(p)


def test_catalog_reads_official_export(tmp_path):
    from ricgraph_topics.catalog import load_catalog

    p = tmp_path / "topics.jsonl"
    p.write_text(
        '{"id":"https://openalex.org/T1","display_name":"Water","description":"Research","works_count":42}\n'
    )
    assert [(t.id, t.name, t.description) for t in load_catalog(p)] == [
        ("https://openalex.org/T1", "Water", "Research")
    ]


def test_embedding_cache_reused_only_with_matching_model_content_and_order(tmp_path):
    from ricgraph_topics.catalog import Topic
    from ricgraph_topics.embeddings import CandidateIndex

    class Embed:
        identity = "v1"

        def __init__(self):
            self.calls = 0

        def verify(self):
            pass

        def embed(self, texts):
            self.calls += 1
            return [[1.0, 0.0] if "Water" in t else [0.0, 1.0] for t in texts]

    model = Embed()
    path = tmp_path / "cache.json"
    topics = (
        Topic("https://openalex.org/T1", "Water", "one"),
        Topic("https://openalex.org/T2", "Space", "two"),
    )
    original = CandidateIndex(topics, model, path)
    assert original.candidates("Water", 1)[0].id == "https://openalex.org/T1"
    calls = model.calls
    CandidateIndex(topics, model, path)
    assert model.calls == calls
    CandidateIndex(topics[::-1], model, path)
    assert model.calls > calls
    calls = model.calls
    CandidateIndex((topics[0], Topic(topics[1].id, "Space", "changed")), model, path)
    assert model.calls > calls
    calls = model.calls
    model.identity = "v2"
    CandidateIndex(topics, model, path)
    assert model.calls > calls
    path.write_text('{"legacy":"no provenance"}')
    CandidateIndex(topics, model, path)
    assert model.calls > calls + 1


def test_bad_embedding_shape_and_nonfinite_values_are_rejected(tmp_path):
    from ricgraph_topics.catalog import Topic
    from ricgraph_topics.embeddings import CandidateIndex, EmbeddingError

    class Bad:
        identity = "bad"

        def verify(self):
            pass

        def embed(self, texts):
            return [[float("nan")]]

    with pytest.raises(EmbeddingError):
        CandidateIndex(
            (Topic("https://openalex.org/T1", "X", "Y"),), Bad(), tmp_path / "cache"
        )


def test_lazy_index_does_not_embed_until_ranking_is_needed(tmp_path):
    from ricgraph_topics.catalog import Topic
    from ricgraph_topics.embeddings import CandidateIndex

    class Embed:
        identity = "model-digest"

        def verify(self):
            pass

        def embed(self, texts):
            raise RuntimeError("actual inference requested")

    path = tmp_path / "missing.json"
    index = CandidateIndex(
        (Topic("https://openalex.org/T1", "Water", "Research"),),
        Embed(),
        path,
        lazy=True,
    )
    assert index.identity and not path.exists()
    with pytest.raises(RuntimeError, match="inference"):
        index.ranked("water")
