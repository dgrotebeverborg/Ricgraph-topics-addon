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
        description="Incremental topic classification and Ricgraph storage."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Process an explicit harvest manifest")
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
                "Start topicsrun: %d publicaties; modellen en database voorbereiden",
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


if __name__ == "__main__":
    raise SystemExit(main())
