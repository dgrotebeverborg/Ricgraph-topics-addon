"""Run a Pure or OpenAlex harvest command then the standalone topics add-on."""

import argparse
import json
from pathlib import Path
from ricgraph_topics.harvest import run_harvest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--abstract-glob")
    parser.add_argument("--source", choices=["pure", "openalex"], default="openalex")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("Supply the absolute harvest command after --")
    report = run_harvest(
        command, args.config, args.output_root, args.abstract_glob, source=args.source
    )
    print(json.dumps(report, indent=2))
    return 0 if report["harvest_exit"] == 0 and report["topics_exit"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
