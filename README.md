# Ricgraph Topics Add-on

The UU deployment uses **MiniLM** to assign OpenAlex topics to research outputs. MiniLM writes the assignments to **`run/results.jsonl`**. A separate service imports that file into Ricgraph so users can search the topics in Explorer.

## 1. Install the classifier alongside Ricgraph

From a Linux shell with Python 3.11, install MiniLM in its own environment:

```bash
git clone https://github.com/dgrotebeverborg/Ricgraph-topics-addon.git
cd Ricgraph-topics-addon
python3.11 -m venv .venv
.venv/bin/python -m pip install 'torch==2.8.0' --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install '.[minilm]'
```

The package includes the runner and a snapshot of the 4,516 OpenAlex topic names and descriptions used at UU. The first run downloads the pinned MiniLM model from Hugging Face. Subsequent runs can use the cached model with `--offline`. Classification runs on CPU and requires only harvest CSVs.

## 2. Generate topics from your harvest

Replace the example path with your Ricgraph Pure harvest CSV. Use `--openalex` for an OpenAlex harvest. You can repeat either flag to include more files. For a first check, the repository includes one synthetic abstract in `examples/minilm-abstracts.csv`.

```bash
.venv/bin/ricgraph-topics-minilm --pure examples/minilm-abstracts.csv --output results/demo
head -n 1 results/demo/results.jsonl
```

For real data, use a separate output directory:

```bash
.venv/bin/ricgraph-topics-minilm --pure /path/to/your/abstracts.csv --output run
```

The CSV needs `NAME,VALUE,CATEGORY,ABSTRACT`; extra columns such as `TITLE` are accepted. If you have only an empty Ricgraph installation, first run a Pure or OpenAlex harvest that exports abstracts. Reuse an output directory to resume the same input; use a fresh directory for a different batch.

The runner uses the Pure abstract when available and otherwise uses the OpenAlex abstract. It skips records without a usable abstract. MiniLM compares the abstract and its individual sentences with 4,516 OpenAlex topics and selects up to four per work.

| File created | Purpose |
|---|---|
| **`run/results.jsonl`** | Completed export for import. Each line contains one work, its DOI or Pure ID, and its assigned topics. |
| `run/review.md` | Readable sample of the first 100 works and their topics. |
| `run/progress.json` | Run status and number of records processed. |
| `run/state.sqlite` | Saved results used to resume an interrupted run. |

## 3. Optional: import into Ricgraph (UU deployment)

The UU deployment has a separate, site-specific MiniLM importer. This repository's `ricgraph-topics import` accepts the OpenAlex v2 review JSON format. A portable import command for MiniLM JSONL is still missing. The commands below refer to the UU deployment only.

The import service reads **`run/results.jsonl`**, finds each existing work by DOI or Pure ID, checks its category and writes the work-to-topic links in Neo4j. It records skipped works and the reason in `withheld.jsonl` in the import directory.

The configured UU batch **has already been imported**. To see the verified counts, run:

```bash
cd ~/apps/ricgraph-topics-minilm-20261123
cat import-20261125/verification.json
```

For a new harvest, prepare a new run directory and an import plan for its result file. The existing service is pinned to the verified batch. Once the service is configured for the intended file, start the import:

```bash
systemctl --user start ricgraph-topics-import.service
```

## 4. Optional: view imported topics in Explorer

With the [Explorer integration](docs/topics-guide.md#2-connect-an-existing-ricgraph-explorer) installed, open **`/topicspage/`** in Ricgraph Explorer. Search for a topic or select several to find works that share all of them. Refresh the page after an import to see the new links from Neo4j.

**History.** David Grote Beverborg and Daan Romijn developed the original prototype at Utrecht University. [Original project](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026) · [Full guide](docs/topics-guide.md) · [Development history](docs/history/)
