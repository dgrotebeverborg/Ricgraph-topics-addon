import json
import pytest
from ricgraph_topics.models import AbstractRecord


class Index:
    identity = "fixed-index"

    def __init__(self):
        self.queries = []

    def ranked(self, text, limit):
        from ricgraph_topics.embeddings import TopicScore

        self.queries.append((text, limit))
        scores = {
            "First sentence. Second sentence.": [("A", 0.9), ("B", 0.5)],
            "First sentence.": [("B", 0.8), ("A", 0.4)],
            "Second sentence.": [("B", 0.7), ("C", 0.6)],
            "research term": [("C", 0.95), ("A", 0.4), ("B", 0.1)],
        }
        return tuple(
            TopicScore("https://openalex.org/T" + {"A": "1", "B": "2", "C": "3"}[k], v)
            for k, v in scores[text][:limit]
        )


class Model:
    digest = "test-model"

    def __init__(self, reply='{"topics":["research term"]}'):
        self.reply = reply

    def verify(self):
        pass

    def chat(self, messages, schema, options):
        self.messages = messages
        return self.reply


def test_original_three_routes_and_weights_with_traceable_evidence():
    from ricgraph_topics.classifier import Classifier

    index = Index()
    model = Model()
    result = Classifier(index, model).classify(
        AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    )
    assert result.method == "original-fusion-v1"
    assert result.topic_ids == (
        "https://openalex.org/T3",
        "https://openalex.org/T2",
        "https://openalex.org/T1",
    )
    scores = {r.topic_id: r for r in result.evidence}
    assert scores["https://openalex.org/T2"].sentence_score == pytest.approx(1.5)
    assert scores["https://openalex.org/T2"].combined_score == pytest.approx(
        0.8 * 0.5 + 0.6 * 1.5
    )
    assert scores["https://openalex.org/T3"].combined_score == pytest.approx(
        0.6 * 0.6 + 1.0 * 0.95
    )
    assert scores["https://openalex.org/T1"].combined_score == pytest.approx(
        0.8 * 0.9 + 0.6 * 0.4
    )
    assert scores["https://openalex.org/T2"].sentence_indices == (1, 2)
    assert [q[0] for q in index.queries] == [
        "First sentence. Second sentence.",
        "First sentence.",
        "Second sentence.",
        "research term",
    ]
    assert result.llm_matches[0].term == "research term"
    assert len(result.llm_matches[0].matches) == 3
    assert "candidates" not in json.loads(model.messages[1]["content"])


def test_explicit_embedding_only_has_no_fabricated_llm_contribution():
    from ricgraph_topics.classifier import Classifier

    result = Classifier(Index(), None).classify(
        AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    )
    assert result.model_digest is None and result.llm_matches == ()
    assert all(e.llm_score == 0 for e in result.evidence)


def test_empty_llm_response_is_distinct_from_error_and_disabled():
    from ricgraph_topics.classifier import Classifier

    r = AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    enabled = Classifier(Index(), Model('{"topics":[]}')).classify(r)
    disabled = Classifier(Index(), None).classify(r)
    assert enabled.topic_ids == disabled.topic_ids
    assert enabled.fingerprint != disabled.fingerprint


@pytest.mark.parametrize(
    "reply",
    [
        "bad",
        "{}",
        '{"topics":"x"}',
        '{"topics":[3]}',
        '{"topics":[" "]}',
        json.dumps({"topics": ["x" * 121]}),
    ],
)
def test_invalid_llm_terms_fail_without_fallback(reply):
    from ricgraph_topics.classifier import Classifier, ClassificationError

    with pytest.raises(ClassificationError):
        Classifier(Index(), Model(reply)).classify(
            AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
        )


def test_llm_failure_is_not_hidden():
    from ricgraph_topics.classifier import Classifier
    from ricgraph_topics.ollama import OllamaError

    class Broken(Model):
        def chat(self, *args):
            raise OllamaError("timeout")

    with pytest.raises(OllamaError):
        Classifier(Index(), Broken()).classify(
            AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
        )


def test_term_deduplication_and_final_limit():
    from ricgraph_topics.classifier import Classifier

    result = Classifier(
        Index(), Model('{"topics":["research term","RESEARCH TERM"]}'), max_topics=1
    ).classify(
        AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    )
    assert len(result.topic_ids) == 1
    assert len(result.llm_matches) == 1


def test_fingerprint_changes_with_fusion_settings():
    from ricgraph_topics.classifier import Classifier

    r = AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    a = Classifier(Index(), Model()).classify(r)
    b = Classifier(Index(), Model(), weights=(0.8, 0.5, 1.0)).classify(r)
    assert a.fingerprint != b.fingerprint


def test_fusion_ranking_matches_actual_prototype_function():
    """Execute only legacy pure scoring functions, avoiding script import side effects."""
    import ast
    from collections import defaultdict
    from pathlib import Path
    from ricgraph_topics.classifier import Classifier

    source = Path(__file__).resolve().parents[1] / "legacy/scripts/make_keywords_from_dois.py"
    tree = ast.parse(source.read_text())
    functions = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and n.name in {"parse_topic_score_column", "add_final_keywords_column"}
    ]
    module = ast.Module(
        body=[
            ast.ImportFrom(
                module="__future__", names=[ast.alias(name="annotations")], level=0
            ),
            *functions,
        ],
        type_ignores=[],
    )
    ns = {"defaultdict": defaultdict}
    exec(compile(ast.fix_missing_locations(module), str(source), "exec"), ns)

    class Rows:
        def iterrows(self):
            yield (
                0,
                {
                    "top_topics_whole": "A (0.90); B (0.50)",
                    "top_topics_sentences": "B (1.50); C (0.60); A (0.40)",
                    "top_topics_llm_matched_1a": "C (0.95)",
                },
            )

        def __setitem__(self, key, value):
            self.final = value

    rows = Rows()
    ns["add_final_keywords_column"](rows)
    result = Classifier(Index(), Model()).classify(
        AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    )
    names = {
        "https://openalex.org/T1": "A",
        "https://openalex.org/T2": "B",
        "https://openalex.org/T3": "C",
    }
    assert "; ".join(names[t] for t in result.topic_ids) == rows.final[0] == "C; B; A"


def test_sentence_totals_are_cut_to_five_before_fusion():
    from ricgraph_topics.classifier import Classifier
    from ricgraph_topics.embeddings import TopicScore

    class Many(Index):
        def ranked(self, text, limit):
            data = {
                "One. Two.": [(5, 0.4)],
                "One.": [(1, 0.9), (2, 0.8), (3, 0.7), (4, 0.6), (5, 0.5)],
                "Two.": [(6, 0.99), (1, 0.01)],
            }[text]
            return tuple(
                TopicScore(f"https://openalex.org/T{i}", score)
                for i, score in data[:limit]
            )

    result = Classifier(Many(), None).classify(
        AbstractRecord("10.1234/a", "article", "One. Two.")
    )
    t5 = next(e for e in result.evidence if e.topic_id == "https://openalex.org/T5")
    assert t5.whole_score == 0.4 and t5.sentence_score == 0
    assert t5.combined_score == pytest.approx(0.32)


def test_rounds_aggregate_sentence_score_not_individual_sentences():
    from ricgraph_topics.classifier import Classifier
    from ricgraph_topics.embeddings import TopicScore

    class Tiny(Index):
        def ranked(self, text, limit):
            return (TopicScore("https://openalex.org/T1", 0.0046),)

    result = Classifier(Tiny(), None).classify(
        AbstractRecord("10.1234/a", "article", "One. Two.")
    )
    assert result.evidence[0].whole_score == 0
    assert result.evidence[0].sentence_score == 0.01
    assert result.evidence[0].combined_score == pytest.approx(0.006)


def test_distinct_llm_terms_mapping_to_same_topic_are_summed():
    from ricgraph_topics.classifier import Classifier

    class SameTopic(Index):
        def ranked(self, text, limit):
            return super().ranked(
                "research term" if text == "another term" else text, limit
            )

    result = Classifier(
        SameTopic(), Model('{"topics":["research term","another term"]}')
    ).classify(
        AbstractRecord("10.1234/a", "article", "First sentence. Second sentence.")
    )
    topic = next(e for e in result.evidence if e.topic_id == "https://openalex.org/T3")
    assert topic.llm_score == pytest.approx(1.9)
    assert topic.combined_score == pytest.approx(2.26)
