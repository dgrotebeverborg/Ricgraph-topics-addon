# Change 8 — visible progress during topic processing

Previously the CLI only produced a final JSON report. As requested, the Python
program now also logs during processing. `cli.py` sets the timestamp and log level;
`pipeline.py` reports the sequence number/total per DOI, classification or cache
reuse, storing, skipping or the error type. Abstract texts and full error payloads
are not logged.

Progress goes to stderr; the final JSON report remains on stdout, allowing each
to be saved separately. For example, from the repository:

```bash
.runtime/addon-venv/bin/python -u -m ricgraph_topics.cli run \
  --config .runtime/practice-100/settings.toml \
  --input .runtime/practice-100/manifest.json \
  > .runtime/practice-100/report.json \
  2> .runtime/practice-100/progress.log
```

In a second terminal: `tail -f .runtime/practice-100/progress.log`.
An already running Python process does not automatically pick up changed logging.

Verification: nine existing pipeline and CLI tests pass. A second start alongside
the 100-publication run already started by the user was correctly rejected by the
existing writer lock. The original process was not interrupted. A separate read-only
progress log was created for that running job:
`.runtime/practice-100/progress-20261104.log`. It counts stored DOI statuses;
it does not replace the original run's final report.

## Check with a second batch of 100 publications

A new selection contains 100 existing test publications with no overlap with the
previous batch. The real run showed that INFO messages from the Neo4j driver
swamped progress messages. The CLI therefore sets only the `ricgraph_topics`
logger to INFO; other libraries keep WARNING and ERROR visible. The final JSON
report remains separate. Nine pipeline/CLI tests also pass with this change.
The add-on's trial run was interrupted and resumed to activate the setting;
already stored results are skipped. The original log is preserved as
`initial-progress.log` under `.runtime/practice-100-logging/`.
