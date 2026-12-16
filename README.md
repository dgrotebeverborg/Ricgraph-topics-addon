# Ricgraph Topics Add-on

This repository remains **private for review**. It will only be made public after
explicit approval. It is an independent derivative repository; its origins are
documented below without an automatic GitHub fork label.

For review: [compare the changes with the original baseline](https://github.com/dgrotebeverborg/Ricgraph-topics-addon/compare/8ea738499ef7d002da618a36344b96fe78b6f58b...main).

Ricgraph Topics assigns existing OpenAlex topics to research outputs and makes those
assignments searchable in Ricgraph Explorer. Three components do the work. The
classifier produces a file, the importer writes the selected links to Neo4j, and
Explorer reads those links when someone opens the Topics page.

## Install the add-on

For the **Explorer integration used on the UU server**, use the
`feat/noninvasive-explorer` branch. Its launcher loads the Topics page through a
systemd user-service override. The installer on `main` uses an older method that
edits one Explorer source file. Choose one installation method per Explorer.

### 1. Install the classifier and importer

The following example uses Linux, Python 3.11+, an existing Ricgraph 3.5
installation and access to this repository. Run the commands from the same
shell. Before classifying, obtain the local OpenAlex v2 model directory, its
model manifest and its topic taxonomy. The harvest CSVs and model files are
separate inputs. [File formats and model setup](docs/file-workflow.md)

```bash
git clone --branch feat/noninvasive-explorer https://github.com/dgrotebeverborg/Ricgraph-topics-addon.git
cd Ricgraph-topics-addon
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[openalex]'
.venv/bin/ricgraph-topics classify --help
```

### 2. Connect an existing Ricgraph Explorer

Install the Explorer integration in **the Python environment that runs Explorer**.
From the add-on checkout above, replace the three example values with your
Explorer environment, Ricgraph checkout and existing systemd user-service name.

```bash
EXPLORER_VENV=/absolute/path/to/explorer-venv
RICGRAPH_ROOT=/absolute/path/to/ricgraph-3.5
EXPLORER_SERVICE=your-explorer.service

"$EXPLORER_VENV/bin/python" -m pip install -e "$PWD[explorer]"
"$EXPLORER_VENV/bin/ricgraph-topics-install-explorer" \
  --ricgraph-root "$RICGRAPH_ROOT" --service "$EXPLORER_SERVICE" --restart
systemctl --user is-active "$EXPLORER_SERVICE"
```

This restarts the selected Explorer once. Open `/topicspage/` at its normal
address. An empty graph gives a page with only its header and footer. After
importing assignments, refresh the page and search for an imported topic.
The launcher also supports a foreground start. [Launcher installation and removal](https://github.com/dgrotebeverborg/Ricgraph-topics-addon/blob/70283df02800bde105fbfe3656d1b6c9cfee0126/docs/operations.md#explorer)

If your deployment must use **only the code on main**, install the base package
in the Explorer environment and follow the source-hook installer and restart
instructions for that branch. [Explorer installation on main](https://github.com/dgrotebeverborg/Ricgraph-topics-addon/blob/2c6b255be4d6081f757d00450e9030f53a06dfd4/docs/operations.md#explorer)

## Run a harvest through to Explorer

1. **Prepare the input.** Create `input.json` listing the Pure or OpenAlex CSVs.
   Abstract CSVs contain `NAME,VALUE,CATEGORY,ABSTRACT`. The item must already
   exist in Ricgraph under the same DOI or Pure ID and category. For the same
   item, a usable Pure abstract takes priority over an OpenAlex abstract.
   [Example input manifest](docs/file-workflow.md#1-choose-input)
2. **Classify locally.** The standard CLI uses the OpenAlex v2 model with title,
   abstract and venue when available. By default it selects up to four candidates
   scoring strictly above 0.10. Use a fresh output filename for each run.

   ```bash
   mkdir -p results
   .venv/bin/ricgraph-topics classify --input input.json \
     --model-dir /path/to/topic-classifier-v2 \
     --model-manifest /path/to/models/MANIFEST.json \
     --taxonomy /path/to/data/topics/topics.json --device cpu \
     --output results/run-001.json
   ```

3. **Review the result.** Read `results/run-001.md`. To change an assignment,
   edit `decision` or `selected_topic_ids` in the JSON file. Use `skip` to
   preserve an item's current topics. Importing an empty selection with
   `include` removes the add-on's existing assignments for that item.
4. **Preview and import.** Point the importer at the Ricgraph database used by
   Explorer. Check the dry-run report, then run the second command to apply the
   reviewed JSON. The importer uses the saved selections without rerunning the model.

   ```bash
   .venv/bin/ricgraph-topics import --input results/run-001.json \
     --ricgraph-ini /path/to/ricgraph.ini --dry-run
   .venv/bin/ricgraph-topics import --input results/run-001.json \
     --ricgraph-ini /path/to/ricgraph.ini
   ```

## How the UU server assigned topics with MiniLM

The UU server also ran a **separate local MiniLM batch**. The `classify`
command above runs OpenAlex v2. To interpret the assignments from the server
batch, use the following method.

1. For each eligible item, the batch took the Pure abstract if available,
   otherwise the OpenAlex abstract. Items without a usable abstract were skipped.
2. The model `all-MiniLM-L6-v2` encoded the name and description of each of
   **4,516 OpenAlex topics**. It also encoded the abstract once as a whole and
   again sentence by sentence. Each model input was limited to **256 tokens**.
   Later sentences in a long abstract could still contribute via the sentence pass.
3. The batch ranked topics by cosine similarity. For the sentence pass it
   summed the similarity scores of topics that ranked highly for individual
   sentences. It then combined the two signals with weights of **0.8** for the
   whole abstract and **0.6** for the accumulated sentence score.
4. The batch kept **up to four** of the highest-ranked topics, with **no minimum
   score**. A score measures similarity and can be weak even for a top-ranked
   topic. The batch used no generative LLM. A separate import made the saved
   assignments available in Ricgraph.

## How Explorer reads the topics

The importer finds the existing research item by its DOI or Pure ID and links it
to topic nodes in the same Neo4j database that Explorer uses. The launcher
loads the add-on's Topics page inside the Explorer process. Opening the page
runs read-only graph queries. A search finds assigned topics by name. Selecting
multiple topics finds items linked to **all** of them. Opening an item shows
its linked topics.

Saving classification files alone leaves the page unchanged. After a successful
import, the next page request reads the new links. There is no model call or
restart for a new batch, and Explorer does not need the classification files.

## Origins

This version builds on
**[UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026)**,
originally developed by **David Grote Beverborg and Daan Romijn** at Utrecht
University. The original Git history and author credits have been preserved.
This development line is based on
[commit 8ea7384](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026/commit/8ea738499ef7d002da618a36344b96fe78b6f58b).

Further development takes place in
**[dgrotebeverborg/Ricgraph-topics-addon](https://github.com/dgrotebeverborg/Ricgraph-topics-addon)**.
The code and branches of the original UU project remain unchanged; that project
remains available as `upstream`. Contributing improvements back to the original
project is a separate, explicit decision for its maintainers.

| Component | Original implementation | This version |
|---|---|---|
| Classification | Whole-abstract and sentence similarity, enriched with LLM terms | Local OpenAlex v2 classifier; score > 0.10, at most four topics |
| Input | DOIs and OpenAlex abstracts from a Ricgraph export | Pure/OpenAlex harvest files; DOIs and Pure IDs |
| Workflow | Update CSV files and reconstruct Ricgraph | Classify to JSON/Markdown, optionally review, then import separately |
| Integration | Prototype scripts | Python package, transactional import, and Topics page for Ricgraph 3.5 |

The original workflow is described later in this README. The documentation below
records the behavior and verification of each development change.

## Standalone add-on with Explorer integration

The standalone `ricgraph-topics` Python package processes harvest files containing
publications, datasets, software, and media. The new workflow is:
**classify → JSON + Markdown → optional review → import → Explorer**.
Classification does not write to Ricgraph; import uses the exact saved result.
DOIs and Pure IDs are supported. The Explorer provides topic search, AND selection,
and topics for individual items.

Start with the [file workflow guide](docs/file-workflow.md).
By default, the local OpenAlex v2 classifier selects topics with **score > 0.10**,
up to four topics per item. The threshold is configurable; model probabilities are
not independently validated relevance scores.
Technical integration has been tested with Ricgraph 3.5. On November 17, 2026,
**8,946 items with 12,751 topic assignments** were imported from the 2026
Pure/OpenAlex harvest; see the [import report](docs/changes/016-bulk-import-2026.md).
Human content validation and visual browser acceptance remain outstanding.

For existing configuration and the legacy route that writes directly to the graph,
see [operations.md](docs/operations.md).

Each change documents its behavior, affected files, and verification:

- [1: Input validation](docs/changes/001-abstract-input.md).
- [2: Local classification](docs/changes/002-local-classification.md).
- [3: Restore the original classification method](docs/changes/003-original-classification.md).
- [4: Safe storage in Ricgraph](docs/changes/004-graph-storage.md).
- [5: Resumable processing after a harvest](docs/changes/005-resumable-harvest.md).
- [6: Explorer integration](docs/changes/006-explorer-integration.md).
- [7: Match the Explorer styling](docs/changes/007-explorer-styling.md).
- [8: Progress logging](docs/changes/008-progress-logging.md).
- [9: Pure/OpenAlex input with source priority](docs/changes/009-pure-openalex-input.md).
- [10: Review file for 100 new publications](docs/changes/010-review-100.md).
- [11: AI content assessment of 100 topic lists](docs/changes/011-ai-review-100.md).
- [12: Plan and feasibility probe for publications, datasets, software, and media](docs/changes/012-multitype-feasibility.md).
- [13: Save results first, then import separately](docs/changes/013-file-workflow.md).
- [14: Topics scoring above 0.10, at most four](docs/changes/014-topic-threshold.md).
- [15: Expanded review of 60 items, including software descriptions](docs/changes/015-expanded-review.md).
- [16: Production import of 8,946 items from the 2026 harvest](docs/changes/016-bulk-import-2026.md).

The legacy route combines whole-abstract, sentence, and LLM-term results using
weighted fusion. See [evaluation](docs/evaluation.md) for the technical and content
assessments performed.

The following sections describe the original prototypes.

This project classifies research abstracts into standardized **OpenAlex Topics**, using text embeddings and optionally a local **LLM** (Large Language Model) for topic enrichment.

It was developed as part of Utrecht University's Ricgraph infrastructure and can run fully offline once data and models are downloaded.

---

## Overview

### What it does
1. Downloads abstracts from OpenAlex based on DOIs in a Ricgraph nodes CSV
2. Downloads all OpenAlex Topics (`topics.jsonl`) and builds embeddings (`topics_embeddings.npy`)
3. Reads local abstracts from the `scripts/texts/` folder
4. Classifies each abstract using three methods:
   - Whole-abstract cosine similarity
   - Sentence-level cosine similarity
   - Optional: LLM-generated topics matched to OpenAlex
5. Combines all results into final, ranked topic keywords
6. Exports results to CSV (`results/` folder)
7. Rebuilds Ricgraph nodes and edges files with topic connections

---

## Original prototype installation

```bash
git clone git@github.com:dgrotebeverborg/Ricgraph-topics-addon.git
cd Ricgraph-topics-addon
python -m venv .venv
source .venv/bin/activate          # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

This installs: `sentence-transformers`, `pandas`, `numpy`, `scikit-learn`, `pyalex`, `tqdm` and optionally `llama-cpp-python` if you use the LLM method.

---

## Configuration

Before running any script, set up your local configuration:

```bash
cp config_example.py config.py
```

Then edit config.py and fill in your values. 
It is recommended to use dynamic relative paths anchored to the project directory to ensure the scripts can be executed from any folder level:

YOUR_EMAIL = "your@email.com"  # Used for the OpenAlex polite pool
NODES_CSV  = os.path.join(PROJECT_ROOT, "import_export/nodes.csv")
EDGES_CSV  = os.path.join(PROJECT_ROOT, "import_export/edges.csv")

> `config.py` is listed in `.gitignore` and will never be committed. Do not share it.

---

## LLM backend

Method 3 (LLM-generated topics) is controlled by the `BACKEND` setting in `scripts/make_keywords_from_dois.py`. The default is `willma`.

| `BACKEND` | Description | Requirements | Link | 
|---|---|---|---|
| `willma` (default) | Remote model via the SURF Willma API (`openai/gpt-oss-120b`). | `Willma_api_key` in `config.py` |
| `llama_local` | Local quantized GGUF model. | GGUF file in `models/` and `llama-cpp-python` | https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct |
| `embedding_only` | No LLM. The "LLM" column is filled with a fallback based on the whole-abstract and sentence-level results. | None |

If the LLM returns no topics for an abstract (for example because of an API error), the pipeline falls back to the embedding-based topics for that abstract and prints a message.

### Remote model (`willma`)

Add your key to `config.py`:

```python
Willma_api_key = "your-key"
```

### Local model (`llama_local`)

Download a quantized GGUF model into the `models/` folder.

Place the downloaded file in `models/`. The default `model_path` in `BACKEND_CONFIGS["llama_local"]` points to `meta-llama-3-8b-instruct.Q4_K_M.gguf`; change it if you use a different file. Then set:

```python
BACKEND = "llama_local"
```

Also install the LLM dependency (not included in `requirements.txt` by default):

```bash
pip install llama-cpp-python
```

### Running without an LLM

Set `BACKEND = "embedding_only"`. Neither `llama-cpp-python` nor a Willma key is used in that case.

`USE_LLM` is derived from `BACKEND` and does not need to be set manually.
---

## Original prototype workflow

This project is part of a larger Ricgraph pipeline. The steps below cover the complete end-to-end process, including steps that run outside this repository.

### Step 1 — Install Ricgraph *(external, one-time)*
Follow the Ricgraph cutting edge installation guide to set up Ricgraph and its dependencies.

### Step 2 — Harvest data into Ricgraph *(external)*
Use Ricgraph's built-in harvest scripts to pull in research output data (publications, persons, organisations) from your sources.

### Step 3 — Export raw data to CSV *(external)*
Use Ricgraph's export functionality to produce the nodes and edges CSV files. The paths to these files go into `config.py` as `NODES_CSV` and `EDGES_CSV`.

### Step 4 — Build topic embeddings *(this project)*
```bash
python scripts/create_embeddings_from_open_alex_topics.py
```
Downloads all OpenAlex Topics and builds the embedding cache (`topics_embeddings.npy`). Only needs to run once, or when you want to refresh the topic data.

### Step 5 — Fetch abstracts *(this project)*
```bash
python scripts/get_abstracts_from_openalex.py
```
Reads DOIs from `NODES_CSV` and downloads the corresponding abstracts from OpenAlex into `scripts/texts/`.

### Step 6 — Classify abstracts *(this project)*
```bash
cd scripts
python make_keywords_from_dois.py
```
Classifies all abstracts and writes topic keywords back into the Ricgraph nodes and edges CSV files. Already-classified DOIs are tracked in `results/classified_registry.json` and skipped on re-runs.

### Step 7 — Reconstruct Ricgraph *(external)*
Use Ricgraph's `construct_ricgraph_from_csv.py` to rebuild the graph database from the updated CSV files, now including the new topic connections.
> **Note for Linux users:** Ricgraph automatically converts input paths to lowercase, which breaks on case-sensitive file systems if your folder contains uppercase letters. 
> To avoid this, navigate into the `results/` folder first and execute the script using a relative path
---

## Output

All results are saved in the `results/` folder:

| File | Description                       |
|---|-----------------------------------|
| `classified_registry.json` | Tracks classified DOIs with timestamps to skip on re-runs |
| `classified_abstracts_openalex.csv` | Compact per-abstract summary table |
| `doi_keyword_ricgraph.csv` | Simple DOI – keyword pairs (long format) |
| `doi_keyword_ricgraph_with_ids.csv` | DOI – topic – OpenAlex ID mapping |
| `extended_report_summary.csv` | Multi-method scoring overview per abstract |
| `extended_report_candidates_long.csv` | All topic candidates from all classification methods with scores |
| `extended_report_llm_raw.csv` | Raw unmapped LLM topics (only generated if `include_llm_raw` is enabled) |
| `extended_report_topics_snapshot.csv` | Metadata snapshot of all OpenAlex topics used for classification|
| `classified-nodes.csv` | Updated Ricgraph nodes file containing the original DOI nodes and new TOPIC nodes |
| `classified-edges.csv` | New Ricgraph edges file establishing the connections between DOIs and TOPICs |

The script runs incrementally; new classification results are automatically appended to these files without overwriting data from previous runs.

---

## Folder structure

```
ricgraph-topics-HUgrad-winter2025-2026/
├── scripts/
│   ├── texts/                                     # Input abstracts (.txt) — not committed
│   ├── get_abstracts_from_openalex.py             # Step 1: fetch abstracts
│   ├── create_embeddings_from_open_alex_topics.py # Step 2: download topics + build embeddings
│   └── make_keywords_from_dois.py                 # Step 3: classify abstracts
├── results/                                       # Output CSV / Excel files — not committed
├── models/                                        # Local LLM .gguf models — not committed
├── config.py                                      # Local config — not committed
├── config_example.py                              # Template to copy to config.py
├── requirements.txt
└── README.md
```

---

## Summary of methods
The methods used for the classification of publications

| Method | Description | Typical use |
|---|---|---|
| Whole-abstract similarity | Encodes the full abstract once. | Fast baseline capturing global meaning. |
| Sentence-level similarity | Encodes each sentence separately and aggregates similarities. | Captures multiple sub-topics within one text. |
| LLM + matching | Uses a local LLM to generate topics, then matches them to OpenAlex. | Provides deeper semantic understanding. |

---

## Original prototype Explorer integration

`ricgraph_explorer_topics.py` adds a Topics page to Ricgraph Explorer. It allows users to select up to 10 topics and find all DOI research outputs and connected researchers that match **all** selected topics (AND logic).

---

## Credits

Developed by David Grote Beverborg and Daan Romijn at Utrecht University,
using open metadata from [OpenAlex](https://openalex.org).
