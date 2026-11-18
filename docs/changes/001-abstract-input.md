# Change 1 — reliably reading and validating abstracts

Date: 3 November 2026. Part of task 2 of the implementation plan.

## Purpose and background

The separate prototypes are getting a shared input layer for the topics add-on.
The next step must be able to rely on one usable abstract per DOI.
Ricgraph 3.5 exports OpenAlex abstracts as UTF-8 CSV with the columns
`NAME`, `CATEGORY`, `VALUE` and `ABSTRACT`. This change supports that output.

This change does not modify the running Ricgraph installation, database, Explorer
or existing scripts. No topics are classified or stored. This is the first
independently installable building block.

## Files and responsibilities

| File | What was added and why |
|---|---|
| `pyproject.toml` | Installable `ricgraph-topics` package, Python 3.11+, console command and test configuration. No runtime dependencies at this stage. |
| `src/ricgraph_topics/__init__.py` | Package without network or database actions on import. |
| `src/ricgraph_topics/models.py` | Fixed data structures for an abstract, skipped row and batch result. |
| `src/ricgraph_topics/inputs.py` | CSV and manifest reader, DOI normalization, validation, deduplication and conflict detection across all files together. |
| `src/ricgraph_topics/config.py` | TOML configuration with paths for the future cache and Ricgraph ini; these files are not opened or created yet. |
| `src/ricgraph_topics/cli.py` | `ricgraph-topics run --dry-run`: validate input and display a JSON report. Without `--dry-run`, an explicit error follows, rather than apparently successful processing. |
| `tests/test_inputs.py`, `tests/test_config.py`, `tests/test_cli.py` | Tests for input contracts, configuration and the command line from another working directory. |
| `tests/fixtures/abstracts.csv`, `examples/` | Synthetic example data, example manifest and configuration; no real abstracts or credentials. |
| `README.md`, this change report and the implementation plan | Getting started, updated status and explanations of the choices made. |

## Behavior before and after

Previously there was no shared input contract for the new add-on. The old scripts
retain their existing behavior. The new input layer does the following:

- `https://doi.org/10.1234/ABC`, `doi:10.1234/abc` and `10.1234/abc` become
  the same DOI. `http(s)://dx.doi.org/` is also supported. URL encoding is decoded
  only in DOI URLs; punctuation in a DOI is preserved.
- Whitespace and line breaks in abstracts are reduced to single spaces.
  UTF-8, an optional BOM, commas and quoted multiline fields are read.
- Identical records for the same DOI are merged, including across CSV files.
  The report counts how many duplicates were merged.
- A missing DOI, abstract or category, an unusable DOI format or a `NAME` other
  than `DOI` produces a skipped row with a reason.
- Different abstracts **or categories** for the same DOI stop the entire batch.
  The error lists the DOI, files and row numbers; no winner is chosen and no
  partial result is returned.
- Missing or malformed CSV columns, duplicate column names and broken CSV stop
  the batch. Additional unique columns are allowed but are not used.

Row numbers in messages are logical CSV record numbers, counting the header as
row 1. For a multiline field, this differs from the physical text line number.
DOI validation checks the format; it does not check online whether the DOI exists.

## Manifest and configuration

`--input` points to a JSON manifest, not directly to a CSV:

```json
{"source": "openalex", "files": ["abstracts-2026.csv"]}
```

Only `source=openalex` is accepted. This is checked before any CSVs are opened.
Paths in `files` are resolved relative to the manifest. Duplicate file paths are
rejected. A directory is never searched automatically. `files: []` means a valid
empty batch, even if an old CSV is next to it. An explicitly listed but missing
file is an error.

The manifest is a declaration by the supplying runner, not independent proof
that a harvest succeeded or a file is fresh. The link to the current successful
harvest and a dedicated output directory will be built in the harvest step.

At this stage, configuration contains only `[paths].cache_path` and
`[paths].ricgraph_ini`. Relative paths are resolved from the TOML file; absolute
paths are also allowed. Unknown or missing settings produce an error so that
typos do not silently select a default. Model settings will be added in the
classification step; `--reprocess` in the processing step.

## Trying it out

From the repository, in a separate environment for the add-on:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/ricgraph-topics --help
.venv/bin/ricgraph-topics run \
  --config examples/topics.toml \
  --input examples/openalex-manifest.json \
  --dry-run
```

The example should report `status: validation_only`, 3 rows read, 1 accepted
record, 1 duplicate and 1 skipped row with `missing_doi`.
The DOI in this example is synthetic; no publications are retrieved.
The CLI prints no abstract texts or database credentials. A valid dry run returns
exit code 0, even with reported skipped rows; a conflict, configuration error or
invalid input returns exit code 2.

For Python use, `read_abstract_csv(path)` returns an `InputBatch`.
The classifier can later use `batch.records`. This deliberately differs from the
provisional `list[AbstractRecord]` in the plan: the batch also retains the necessary
messages and counts, so skipped rows do not go unnoticed.

## Verification and impact

The input and configuration tests were first run without an implementation:
27 tests failed because the new package was missing. They passed after implementation.
The CLI tests initially failed because the command was missing. An additional
error test showed that a malformed URL raised a parser exception; it is now
reported as an invalid DOI.

Final checks:

- `python3 -m pytest -q`: **48 passed, 2 skipped**. The 35 new tests pass;
  the existing unit tests remain green. The two database integration tests are
  deliberately not enabled: this change does not access a database.
- Installation with `pip install -e .` in `.runtime/addon-venv` succeeded.
  The first installation attempt with build isolation disabled lacked setuptools
  in the empty environment; normal installation built the package successfully.
- The actual installed `ricgraph-topics --help` and example dry run were executed
  from `/tmp`. The result was exactly 3 read, 1 accepted, 1 duplicate and 1 skipped
  record, with `status=validation_only`.
- Independent code review found no major substantive problems. One edge case with
  a NUL character in a file path was reproduced with two initially failing tests
  and fixed: invalid paths now produce a validation error instead of a traceback.
- `git diff --check` passed.

There is no change to the existing harvest, model choice or graph. The dry-run
report says only that input validation was performed, not that classification or
processing succeeded. The next change will connect the classifier to these records.
