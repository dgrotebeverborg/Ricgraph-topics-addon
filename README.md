# Ricgraph Topics Add-on

The UU deployment uses **MiniLM** to assign OpenAlex topics to research outputs. MiniLM writes the assignments to **`run/results.jsonl`**. A separate service imports that file into Ricgraph so users can search the topics in Explorer.

## 1. Install the classifier on a new Linux server

Use Python 3.11 and a working systemd user manager. For classification alone, install the add-on package and the CPU model dependencies below. The prototype's `legacy/requirements.txt`, Willma credentials, a GPU, a running Ricgraph database and Explorer are all unnecessary for this step.

First obtain **`minilm_file_run.py` and the complete `assets/` directory** from the UU deployment maintainer. These deployment files are separate from this Git repository. Place them in `~/ricgraph-minilm/`. The directory must contain `assets/model/`, `assets/topics.jsonl` and `assets/assets.json`.

```bash
cd ~/ricgraph-minilm
git clone https://github.com/dgrotebeverborg/Ricgraph-topics-addon.git addon
python3.11 -m venv venv
venv/bin/python -m pip install 'torch==2.8.0' --index-url https://download.pytorch.org/whl/cpu
venv/bin/python -m pip install ./addon 'sentence-transformers==5.1.2' 'transformers==4.57.6'
```

The runner reads CSVs from a harvest directory. As supplied, it expects all three annual files for each year from 2017 through 2026: `pure_resout_abstracts-YYYY-UU.csv`, `pure_pressmedia_abstracts-YYYY-UU.csv` and `openalex_abstracts-YYYY-UU.csv`, plus `pure_datasets_abstracts-UU.csv`. Required columns are `NAME,VALUE,CATEGORY,ABSTRACT`. For a different harvest layout, adapt the input list in the runner first.

## 2. Generate topics

From `~/ricgraph-minilm/`, replace the harvest path and run the classifier as a user service. The runner checks that network sockets are blocked during classification and loads its model from the local assets.

```bash
HARVEST_DIR=/absolute/path/to/harvest
systemd-run --user --unit=ricgraph-topics-minilm --collect \
  --property=RestrictAddressFamilies=AF_UNIX --property=NoNewPrivileges=yes \
  "$PWD/venv/bin/python" -u "$PWD/minilm_file_run.py" --base "$PWD" --harvest "$HARVEST_DIR"
journalctl --user -u ricgraph-topics-minilm -f
```

When the batch finishes, read `run/progress.json` and `run/results.jsonl`. For classification alone, stop here.

The runner uses the Pure abstract when available and otherwise uses the OpenAlex abstract. It skips records without a usable abstract. MiniLM compares the abstract and its individual sentences with 4,516 OpenAlex topics and selects up to four per work.

| File created | Purpose |
|---|---|
| **`run/results.jsonl`** | Completed export for import. Each line contains one work, its DOI or Pure ID, and its assigned topics. |
| `run/review.md` | Readable sample of the first 100 works and their topics. |
| `run/progress.json` | Run status and number of records processed. |
| `run/state.sqlite` | Saved results used to resume an interrupted run. |

## 3. Optional: import into Ricgraph (UU deployment)

The following commands apply to the existing UU deployment. On a new server, graph import requires a separately configured importer and target database.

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
