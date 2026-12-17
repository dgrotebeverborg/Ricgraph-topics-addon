# Ricgraph Topics Add-on

Assign OpenAlex topics to research outputs and browse them in Ricgraph Explorer. Set up the add-on once (step 1), then repeat steps 2–4 for each harvest.

### 1. Install the tools and connect Explorer

Start with Linux, Python 3.11+ and a running Ricgraph 3.5 Explorer. Run these commands in the same shell. Replace the example paths and service name with your own.

```bash
git clone https://github.com/dgrotebeverborg/Ricgraph-topics-addon.git
cd Ricgraph-topics-addon
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[openalex]'
```

Install the Topics page in **Explorer’s own Python environment**. The second command restarts the existing Explorer user service with the page enabled.

```bash
EXPLORER_VENV=/path/to/explorer-venv
"$EXPLORER_VENV/bin/python" -m pip install -e "$PWD[explorer]"
"$EXPLORER_VENV/bin/ricgraph-topics-install-explorer" \
  --ricgraph-root /path/to/ricgraph-3.5 --service your-explorer.service --restart
```

### 2. Prepare the input

From the repository directory, save your Pure harvest as `abstracts.csv` with columns `NAME,VALUE,CATEGORY,ABSTRACT`. The items must already exist in Ricgraph. Save the following as `input.json` beside the CSV. For an OpenAlex harvest, change `pure` to `openalex`.

```json
{"schema":"ricgraph-topics-input/v1","sources":[{"source":"pure","files":["abstracts.csv"],"metadata_files":[]}]}
```

### 3. Generate and review topic suggestions

Use the local OpenAlex v2.0.0 model weights, manifest and taxonomy. Substitute their paths below and choose a fresh output filename for each harvest. [OpenAlex model setup](https://github.com/ourresearch/openalex-topic-classification/blob/98df3b96c36128819075dd86949c9f18411fab40/v2/REPRODUCE.md)

```bash
mkdir -p results
ricgraph-topics classify --input input.json --device cpu \
  --model-dir /path/to/topic-classifier-v2 --model-manifest /path/to/models/MANIFEST.json \
  --taxonomy /path/to/data/topics/topics.json --output results/run-001.json
```

Read `results/run-001.md` to review up to four suggested topics per item. The importer uses **the JSON file**. To leave an item’s existing assignments untouched, set its JSON decision to `skip`. [Review options](docs/file-workflow.md#3-optionally-review)

### 4. Import the reviewed file and open Explorer

Use the `ricgraph.ini` for the database your Explorer reads. The first command previews changes. Check its report before running the second command, which writes the selected links to the graph.

```bash
RICGRAPH_INI=/path/to/ricgraph.ini
ricgraph-topics import --input results/run-001.json --ricgraph-ini "$RICGRAPH_INI" --dry-run
ricgraph-topics import --input results/run-001.json --ricgraph-ini "$RICGRAPH_INI"
```

Open or refresh `/topicspage/` on your Explorer and search for an imported topic. Explorer reads the new links immediately.

**History.** David Grote Beverborg and Daan Romijn developed the original prototype at Utrecht University. [Original project](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026) · [Full guide, including the UU MiniLM workflow](docs/topics-guide.md)
