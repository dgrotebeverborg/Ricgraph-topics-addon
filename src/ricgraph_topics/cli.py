"""Validate or process an explicit harvest manifest."""

import argparse
from dataclasses import asdict
import json
import logging
from pathlib import Path

from .config import ConfigError, load_settings
from .inputs import InputError, read_manifest
from .pipeline import RunReport


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Classify to a reviewable file, then import into Ricgraph."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    classify = commands.add_parser(
        "classify", help="Create results and review; no database access"
    )
    classify.add_argument("--input", type=Path, required=True)
    classify.add_argument("--model-dir", type=Path, required=True)
    classify.add_argument("--model-manifest", type=Path, required=True)
    classify.add_argument("--taxonomy", type=Path, required=True)
    classify.add_argument("--output", type=Path, required=True)
    classify.add_argument("--review", type=Path)
    classify.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    classify.add_argument("--threshold", type=float, default=0.10,
                          help="Select scores strictly above this value (0 to 1; default 0.10)")
    classify.add_argument("--max-topics", type=int, default=4, choices=range(1, 5),
                          help="Maximum selected topics per item (default 4)")
    importer = commands.add_parser(
        "import", help="Import a reviewed result file; no model calls"
    )
    importer.add_argument("--input", type=Path, required=True)
    importer.add_argument("--ricgraph-ini", type=Path, required=True)
    importer.add_argument(
        "--dry-run", action="store_true", help="Check graph targets without writes"
    )
    run = commands.add_parser(
        "run", help="Legacy: classify and write directly to Ricgraph"
    )
    run.add_argument("--config", type=Path, required=True)
    run.add_argument(
        "--input", type=Path, required=True, help="JSON manifest with source and files"
    )
    run.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate only; no model or database calls",
    )
    run.add_argument(
        "--reprocess",
        action="store_true",
        help="Classify again without reusing prior results",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("ricgraph_topics").setLevel(logging.INFO)
    if args.command in {"classify", "import"}:
        try:
            if args.command == "classify":
                from .artifacts import validate_selection_policy

                validate_selection_policy({"threshold": args.threshold, "max_topics": args.max_topics})
            return _file_command(args)
        except (ValueError, RuntimeError, OSError) as exc:
            parser.error(str(exc))
    try:
        settings = load_settings(args.config)
        batch = read_manifest(args.input)
    except (ConfigError, InputError) as exc:
        parser.error(str(exc))
    if not args.dry_run:
        if not batch.records:
            print(
                json.dumps(
                    dict(
                        asdict(RunReport()),
                        status="empty_batch",
                        skipped=len(batch.issues),
                        duplicates=batch.duplicates,
                        superseded=batch.superseded,
                        conflicted_dois=batch.conflicted_dois,
                        sources={"pure": 0, "openalex": 0},
                    ),
                    indent=2,
                )
            )
            return 0
        if settings.catalog_path is None:
            parser.error("Configure [classification].catalog_path or use --dry-run")
        from .runtime import execute

        try:
            protected = [args.input, *batch.input_paths]
            logging.getLogger("ricgraph_topics.cli").info(
                "Starting topic run: %d publications; preparing models and database",
                len(batch.records),
            )
            report = execute(
                batch.records, settings, args.reprocess, protected_paths=protected
            )
        except (ValueError, RuntimeError, OSError) as exc:
            parser.error(str(exc))
        payload = asdict(report)
        payload.update(
            status="complete" if report.failed == 0 else "partial_failure",
            skipped=len(batch.issues),
            duplicates=batch.duplicates,
            superseded=batch.superseded,
            conflicted_dois=batch.conflicted_dois,
            sources={
                source: sum(r.source == source for r in batch.records)
                for source in ("pure", "openalex")
            },
        )
        print(json.dumps(payload, indent=2))
        return 1 if report.failed else 0
    report = {
        "status": "validation_only",
        "rows_read": batch.rows_read,
        "accepted": len(batch.records),
        "duplicates": batch.duplicates,
        "superseded": batch.superseded,
        "conflicted_dois": batch.conflicted_dois,
        "sources": {
            source: sum(r.source == source for r in batch.records)
            for source in ("pure", "openalex")
        },
        "skipped": len(batch.issues),
        "issues": [dict(asdict(issue), path=str(issue.path)) for issue in batch.issues],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _file_command(args):
    from .artifacts import export_classifications, read_artifact

    if args.command == "classify":
        from .transfer_inputs import read_transfer_manifest
        from .openalex_classifier import OpenAlexClassifier

        batch = read_transfer_manifest(args.input)
        # Refuse accidental replacement before spending time loading model files.
        output_paths = [args.output, args.review or args.output.with_suffix(".md")]
        for path in output_paths:
            if path.exists() or path.is_symlink():
                raise FileExistsError(f"Output already exists: {path}")
        classifier = OpenAlexClassifier(
            args.model_dir, args.model_manifest, args.taxonomy, device=args.device
        )
        data = export_classifications(
            batch.records,
            classifier,
            args.output,
            args.review,
            provenance={
                "input_manifest": str(args.input.resolve()),
                "input_files": [str(p) for p in batch.input_paths],
                "rows_read": batch.rows_read,
                "superseded": batch.superseded,
            },
            protected_paths=[*batch.input_paths, args.model_manifest, args.taxonomy],
            selection_policy={"threshold": args.threshold, "max_topics": args.max_topics},
        )
        print(
            json.dumps(
                {
                    "status": "exported",
                    "records": len(data["records"]),
                    "result": str(args.output),
                    "review": str(args.review or args.output.with_suffix(".md")),
                    "graph_written": False,
                },
                indent=2,
            )
        )
        return 0

    from .graph import GraphStore
    from .transfer import artifact_topics, import_results

    if args.input.suffix.lower() == ".jsonl":
        from .minilm_import import import_minilm

        report = import_minilm(args.input, args.ricgraph_ini, args.dry_run)
        print(json.dumps(report, indent=2))
        return 1 if report["failed"] else 0

    data = read_artifact(args.input)
    store = GraphStore.from_ini(args.ricgraph_ini, artifact_topics(data))
    try:
        report = import_results(data, store, dry_run=args.dry_run)
    finally:
        store.close()
    print(json.dumps(report, indent=2))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
