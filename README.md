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

To check the installation, run the included example from the add-on directory:

```bash
.venv/bin/ricgraph-topics-minilm --pure examples/minilm-abstracts.csv --output results/demo
head -n 1 results/demo/results.jsonl
```

**Find your abstracts.** Run your usual Ricgraph 3.5 harvest (`harvest_pure_to_ricgraph.py` or `harvest_openalex_to_ricgraph.py`). If you already ran it, use its existing output. When the harvester finds abstracts, it writes a CSV in the harvest’s working directory and prints the filename in the harvest log.

| Harvest | Example filename for Utrecht University | Runner flag |
|---|---|---|
| Pure research outputs | `pure_resout_abstracts-2026-UU.csv` | `--pure` |
| OpenAlex works | `openalex_abstracts-2026-UU.csv` | `--openalex` |
| Pure datasets or press/media | `pure_datasets_abstracts-UU.csv` or `pure_pressmedia_abstracts-2026-UU.csv` | `--pure` |

**Classify your harvest.** From the add-on directory, pass the path to your actual CSV. It needs the columns `NAME`, `VALUE`, `CATEGORY` and `ABSTRACT`; extra columns such as `TITLE` are accepted. Repeat the source flags to include multiple files in one run.

```bash
.venv/bin/ricgraph-topics-minilm --pure /path/to/harvest/pure_resout_abstracts-2026-UU.csv --output run
```

The assigned topics are in **`run/results.jsonl`**. If you only need the classifications, you can stop here. To make the topics searchable in Ricgraph Explorer, continue with steps 3 and 4.

**Monthly harvests.** For each monthly harvest, rerun the same command with the latest CSV and **the same `--output run` directory**. Keep `run/state.sqlite`, including when upgrading from a previous installation. The runner reuses classifications for unchanged abstracts and processes new or changed abstracts. A model, catalog or classification-settings change triggers reclassification. Each export contains the complete current selection.

The runner uses the Pure abstract when available and otherwise uses the OpenAlex abstract. It skips records without a usable abstract. MiniLM compares the abstract and its individual sentences with 4,516 OpenAlex topics and selects up to four per work.

| File created | Purpose |
|---|---|
| **`run/results.jsonl`** | Completed export for import. Each line contains one work, its DOI or Pure ID, and its assigned topics. |
| `run/review.md` | Readable sample of the first 100 works and their topics. |
| `run/method.json` | Model and pipeline details used to validate the import. |
| `run/progress.json` | Run status, newly classified count (`this_process_records`) and cached count (`reused`). |
| `run/state.sqlite` | Persistent classification cache across harvests and interrupted runs. |

## 3. Import into your Ricgraph database

Point the importer at the same `ricgraph.ini` as your Explorer. Keep `results.jsonl`, `method.json` and `progress.json` together in the completed run directory. Preview the import, check the reported counts and reasons, then apply it:

```bash
RICGRAPH_INI=/path/to/your/ricgraph.ini
.venv/bin/ricgraph-topics import --input run/results.jsonl --ricgraph-ini "$RICGRAPH_INI" --dry-run
.venv/bin/ricgraph-topics import --input run/results.jsonl --ricgraph-ini "$RICGRAPH_INI"
```

Each work must already exist with the same DOI or Pure ID and category. The example uses a synthetic DOI.

Import the new `results.jsonl` after each harvest. Changed MiniLM assignments update the add-on’s own topic links automatically, preserving manual links. Repeating the import reports `unchanged`. Works absent from the export keep their links. The report lists unmatched works, older conflicting exports, other classification methods and attempts to replace a Pure assignment with an OpenAlex abstract under `withheld`.

## 4. View imported topics in Explorer

Install the [Explorer integration](docs/topics-guide.md#2-connect-an-existing-ricgraph-explorer) once in the Python environment that runs Ricgraph Explorer. Then open **`/topicspage/`** in Ricgraph Explorer. Search for a topic or select several to find works that share all of them. Refresh the page after an import to see the new links from Neo4j.

**History.** David Grote Beverborg and Daan Romijn developed the original prototype at Utrecht University. [Original project](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026) · [Full guide](docs/topics-guide.md) · [Development history](docs/history/)
