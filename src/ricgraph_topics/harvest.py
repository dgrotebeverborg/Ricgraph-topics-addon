"""Run harvest in a fresh directory, then process only its declared CSV outputs."""

import json
from pathlib import Path
import subprocess
import sys
import uuid


def run_harvest(
    command, config, output_root, pattern=None, topics_command=None, source="openalex"
):
    if source not in {"pure", "openalex"}:
        raise ValueError("Harvest source must be pure or openalex")
    pattern = (
        pattern
        if pattern is not None
        else ("pure_*abstracts*.csv" if source == "pure" else "openalex_abstracts*.csv")
    )
    if not command or Path(pattern).is_absolute() or ".." in Path(pattern).parts:
        raise ValueError("Harvest command and relative output pattern required")
    directory = Path(output_root).resolve() / uuid.uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    report = {
        "run_dir": str(directory),
        "harvest_exit": None,
        "topics_exit": None,
        "manifest": None,
    }
    try:
        with (directory / "harvest.log").open("w") as log:
            report["harvest_exit"] = subprocess.run(
                command,
                cwd=directory,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            ).returncode
        if report["harvest_exit"] != 0:
            return report
        files = []
        for path in sorted(directory.glob(pattern)):
            if not path.is_file():
                continue
            resolved = path.resolve()
            if not resolved.is_relative_to(directory):
                raise ValueError("Harvest output escapes its run directory")
            files.append(str(resolved.relative_to(directory)))
        manifest = directory / "manifest.json"
        manifest.write_text(json.dumps({"source": source, "files": files}, indent=2))
        report["manifest"] = str(manifest)
        argv = topics_command or [sys.executable, "-m", "ricgraph_topics.cli", "run"]
        with (directory / "topics.log").open("w") as log:
            report["topics_exit"] = subprocess.run(
                [
                    *argv,
                    "--config",
                    str(Path(config).resolve()),
                    "--input",
                    str(manifest),
                ],
                cwd=directory,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            ).returncode
        return report
    finally:
        (directory / "run-report.json").write_text(json.dumps(report, indent=2))
