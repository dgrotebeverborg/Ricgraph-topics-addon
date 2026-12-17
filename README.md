# Ricgraph Topics Add-on

The UU deployment uses **MiniLM** to assign OpenAlex topics to research outputs. MiniLM writes the assignments to **`run/results.jsonl`**. Use the included importer to link those topics to existing items in Ricgraph. Users can then search the links on the Topics page in Explorer.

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
| `run/method.json` | Model and pipeline details used to validate the import. |
| `run/progress.json` | Run status and number of records processed. |
| `run/state.sqlite` | Saved results used to resume an interrupted run. |

## 3. Optional: import into your Ricgraph database

Point the importer at the same `ricgraph.ini` as your Explorer. Keep `results.jsonl`, `method.json` and `progress.json` together in the completed run directory. Preview the import, check the reported counts and reasons, then apply it:

```bash
RICGRAPH_INI=/path/to/your/ricgraph.ini
.venv/bin/ricgraph-topics import --input run/results.jsonl --ricgraph-ini "$RICGRAPH_INI" --dry-run
.venv/bin/ricgraph-topics import --input run/results.jsonl --ricgraph-ini "$RICGRAPH_INI"
```

Each work must already exist with the same DOI or Pure ID and category. The report lists unmatched works and differing existing classifications under `withheld`. Repeating a successful import reports its links as `unchanged`. The classifier-only example uses a synthetic DOI; use a real harvest to see matches in your own graph.

## 4. Optional: view imported topics in Explorer

With the [Explorer integration](docs/topics-guide.md#2-connect-an-existing-ricgraph-explorer) installed, open **`/topicspage/`** in Ricgraph Explorer. Search for a topic or select several to find works that share all of them. Refresh the page after an import to see the new links from Neo4j.

**History.** David Grote Beverborg and Daan Romijn developed the original prototype at Utrecht University. [Original project](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026) · [Full guide](docs/topics-guide.md) · [Development history](docs/history/)
