# Ricgraph Topics Add-on

Deze repository blijft voorlopig **privé voor review**. Openbaar maken gebeurt
pas na expliciete goedkeuring. Het is een zelfstandige afgeleide repository;
de herkomst is hieronder vastgelegd, zonder automatische GitHub-forkvermelding.

Voor review: [bekijk de wijzigingen ten opzichte van de oorspronkelijke basis](https://github.com/dgrotebeverborg/Ricgraph-topics-addon/compare/8ea738499ef7d002da618a36344b96fe78b6f58b...main).

## Herkomst

Deze versie bouwt voort op
**[UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026)**,
oorspronkelijk ontwikkeld door **David Grote Beverborg en Daan Romijn** binnen
Utrecht University. De oorspronkelijke Git-geschiedenis en auteursvermeldingen
zijn behouden. De basis van deze ontwikkellijn is
[commit 8ea7384](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026/commit/8ea738499ef7d002da618a36344b96fe78b6f58b).

De verdere ontwikkeling gebeurt in
**[dgrotebeverborg/Ricgraph-topics-addon](https://github.com/dgrotebeverborg/Ricgraph-topics-addon)**.
De code en branches van het oorspronkelijke UU-project blijven ongewijzigd;
het oorspronkelijke project blijft als `upstream` beschikbaar. Eventuele
verbeteringen terugbrengen naar het oorspronkelijke project is een afzonderlijke,
expliciete keuze van de beheerders.

| Onderdeel | Oorspronkelijke implementatie | Deze doorontwikkeling |
|---|---|---|
| Classificatie | Abstract- en zinsvergelijking, aangevuld met LLM-termen | Lokale OpenAlex v2-classifier; score > 0,10, maximaal vier topics |
| Invoer | DOI's en OpenAlex-abstracts vanuit een Ricgraph-export | Pure/OpenAlex-harvestbestanden; DOI's en Pure-ID's |
| Workflow | CSV-bestanden aanpassen en Ricgraph reconstrueren | Classificeren naar JSON/Markdown, eventueel beoordelen, apart importeren |
| Integratie | Prototype-scripts | Python-package, transactionele import en Topics-pagina voor Ricgraph 3.5 |

De oorspronkelijke werkwijze staat verderop in deze README. Gedrag en verificatie
van de doorontwikkeling zijn per wijziging vastgelegd in de documentatie hieronder.

## Zelfstandige add-on met Explorer-integratie

De zelfstandige Python-package `ricgraph-topics` verwerkt harvestbestanden met
publicaties, datasets, software en media. De nieuwe workflow is:
**classify → JSON + Markdown → eventueel controleren → import → Explorer**.
Classificeren schrijft niet naar Ricgraph; importeren gebruikt exact het opgeslagen resultaat.
Ondersteund zijn DOI's en Pure-ID's. De Explorer biedt topiczoeken, AND-selectie en topics per item.

Begin bij de [gebruikershandleiding voor de bestandsworkflow](docs/file-workflow.md).
De lokale OpenAlex v2-classifier selecteert standaard topics met score **> 0,10**,
met maximaal vier topics per item. De drempel is instelbaar; modelkansen zijn geen
onafhankelijk gevalideerde relevantiescores.
Technische integratie is getest op Ricgraph 3.5. Op 17 november 2026 zijn
**8.946 items met 12.751 topictoekenningen** uit de 2026 Pure/OpenAlex-harvest
geïmporteerd; zie het [importverslag](docs/changes/016-bulk-import-2026.md).
Menselijke inhoudelijke validatie en visuele browseracceptatie blijven open.

Bestaande configuratie en de legacy-route die direct schrijft: [operations.md](docs/operations.md).

Per aanpassing zijn gedrag, bestanden en verificatie beschreven:

- [1: Invoercontrole](docs/changes/001-abstract-input.md).
- [2: Lokale classificatie](docs/changes/002-local-classification.md).
- [3: Oorspronkelijke classificatie herstellen](docs/changes/003-original-classification.md).
- [4: Veilige opslag in Ricgraph](docs/changes/004-graph-storage.md).
- [5: Hervatbare verwerking na een harvest](docs/changes/005-resumable-harvest.md).
- [6: Explorer-integratie](docs/changes/006-explorer-integration.md).
- [7: Opmaak aansluiten bij Explorer](docs/changes/007-explorer-styling.md).
- [8: Voortgang loggen](docs/changes/008-progress-logging.md).
- [9: Pure/OpenAlex-invoer met bronprioriteit](docs/changes/009-pure-openalex-input.md).
- [10: Beoordelingsbestand voor 100 nieuwe publicaties](docs/changes/010-review-100.md).
- [11: Inhoudelijke AI-beoordeling van de 100 topiclijsten](docs/changes/011-ai-review-100.md).
- [12: Plan en haalbaarheidsproef voor publicaties, datasets, software en media](docs/changes/012-multitype-feasibility.md).

- [13: Eerst een resultaatbestand, daarna aparte import](docs/changes/013-file-workflow.md).
- [14: Topics met score boven 0,10, maximaal vier](docs/changes/014-topic-threshold.md).
- [15: Grotere beoordeling van 60 items, met softwarebeschrijvingen](docs/changes/015-expanded-review.md).
- [16: Productie-import van 8.946 items uit de 2026-harvest](docs/changes/016-bulk-import-2026.md).

De legacy-route gebruikt abstract + zinnen + LLM-termen met gewogen samenvoeging.
Zie [evaluatie](docs/evaluation.md) voor wat technisch en inhoudelijk is beoordeeld.

De beschrijving hieronder betreft de oorspronkelijke prototypes.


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

## Installation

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

## Full workflow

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

## Ricgraph Explorer integration

`ricgraph_explorer_topics.py` adds a Topics page to Ricgraph Explorer. It allows users to select up to 10 topics and find all DOI research outputs and connected researchers that match **all** selected topics (AND logic).

---

## Credits

Developed by David Grote Beverborg and Daan Romijn at Utrecht University,
using open metadata from [OpenAlex](https://openalex.org).
