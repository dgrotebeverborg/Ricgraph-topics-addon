# Ricgraph Topics Add-on

The UU deployment uses **MiniLM** to assign OpenAlex topics to research outputs. MiniLM writes the assignments to **`run/results.jsonl`**. A separate service imports that file into Ricgraph so users can search the topics in Explorer.

## 1. Installation

**On the UU server**, the classifier, importer and Explorer integration are already installed. Run the commands below from the deployment directory as the user that owns the services.

```bash
cd ~/apps/ricgraph-topics-minilm-20261123
```

**On a new server**, install the [Ricgraph 3.5 Explorer integration](docs/topics-guide.md#2-connect-an-existing-ricgraph-explorer). Reproducing the UU workflow also requires the deployment’s MiniLM runner (`minilm_file_run.py`), model files, import scripts and systemd user services. The repository provides only part of that setup. The packaged `ricgraph-topics classify` command runs the separate OpenAlex v2 classifier.

## 2. Generate topics

Start or resume the **configured harvest** and check its progress:

```bash
systemctl --user start ricgraph-topics-minilm.service
cat run/progress.json
```

The runner uses the Pure abstract when available and otherwise uses the OpenAlex abstract. It skips records without a usable abstract. MiniLM compares the abstract and its individual sentences with 4,516 OpenAlex topics and selects up to four per work.

| File created | Purpose |
|---|---|
| **`run/results.jsonl`** | Completed export for import. Each line contains one work, its DOI or Pure ID, and its assigned topics. |
| `run/review.md` | Readable sample of the first 100 works and their topics. |
| `run/progress.json` | Run status and number of records processed. |
| `run/state.sqlite` | Saved results used to resume an interrupted run. |

## 3. Import the assignments into Ricgraph

The import service reads **`run/results.jsonl`**, finds each existing work by DOI or Pure ID, checks its category and writes the work-to-topic links in Neo4j. It records skipped works and the reason in `withheld.jsonl` in the import directory.

The configured UU batch **has already been imported**. To see the verified counts, run:

```bash
cat import-20261125/verification.json
```

For a new harvest, prepare a new run directory and an import plan for its result file. The existing service is pinned to the verified batch. Once the service is configured for the intended file, start the import:

```bash
systemctl --user start ricgraph-topics-import.service
```

## 4. View topics in Explorer

Open **`/topicspage/`** in Ricgraph Explorer. Search for a topic or select several to find works that share all of them. Refresh the page after an import to see the new links from Neo4j.

**History.** David Grote Beverborg and Daan Romijn developed the original prototype at Utrecht University. [Original project](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026) · [Full guide](docs/topics-guide.md) · [Development history](docs/history/)
