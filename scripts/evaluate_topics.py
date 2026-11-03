"""Compare local classifiers on the same validated abstracts, without graph writes.

Run with the installed ricgraph-topics environment. Results are for human review,
not an automatic accuracy certification.
"""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

from ricgraph_topics.catalog import load_catalog
from ricgraph_topics.classifier import Classifier, ClassificationError
from ricgraph_topics.candidate_classifier import CandidateClassifier
from ricgraph_topics.embeddings import CandidateIndex, EmbeddingError
from ricgraph_topics.inputs import read_manifest
from ricgraph_topics.ollama import OllamaEmbedder, OllamaModel, OllamaError


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="OpenAlex manifest")
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--embedding-model", default="nomic-embed-text:latest")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument(
        "--method",
        choices=["original-fusion", "candidate-llm"],
        default="original-fusion",
    )
    args = parser.parse_args(argv)
    batch = read_manifest(args.input)
    if not batch.records:
        parser.error("Evaluation requires at least one valid abstract")
    topics = load_catalog(args.catalog)
    embedder = OllamaEmbedder(OllamaModel(args.embedding_model, base_url=args.base_url))
    index = CandidateIndex(topics, embedder, args.cache)
    report = {
        "status": "human_review_pending",
        "method": args.method,
        "catalog_topics": len(topics),
        "index_identity": index.identity,
        "embedding": embedder.identity,
        "input_rows": batch.rows_read,
        "skipped": len(batch.issues),
        "duplicates": batch.duplicates,
        "models": [],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def save():
        temporary = args.output.with_suffix(args.output.suffix + ".tmp")
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2))
        temporary.replace(args.output)

    failed = False
    for name in args.models:
        model = OllamaModel(name, base_url=args.base_url)
        factory = (
            Classifier if args.method == "original-fusion" else CandidateClassifier
        )
        classifier = factory(index, model)
        run = {
            "name": name,
            "digest": model.digest,
            "pipeline_fingerprint": classifier.pipeline_fingerprint,
            "results": [],
        }
        report["models"].append(run)
        save()
        for number, record in enumerate(batch.records, 1):
            start = time.monotonic()
            row = {"doi": record.doi, "human_relevance": None}
            try:
                result = classifier.classify(record)
                row.update(asdict(result), status="ok")
            except (ClassificationError, OllamaError, EmbeddingError) as exc:
                failed = True
                row.update(
                    status="error", error_type=type(exc).__name__, error=str(exc)
                )
            row["seconds"] = round(time.monotonic() - start, 3)
            run["results"].append(row)
            save()
            print(
                name,
                number,
                "/",
                len(batch.records),
                row["status"],
                row["seconds"],
                "seconds",
                flush=True,
            )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
