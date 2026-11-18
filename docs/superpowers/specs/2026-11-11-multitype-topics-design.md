# Topics for Pure publications, datasets, software and media

## Goal and assignment

The user requests a plan followed by tests and authorizes harvesting Ricgraph.
The addon remains a standalone Python program. The first result is a
reproducible feasibility trial with real source records, before the
new classifier and multiple identifiers are built into the product.

## Design

Use the title, abstract/description and actual source name as input for the
published OpenAlex v2 classifier. No fabricated descriptions and no executing
instructions from source content. Missing text is a measured limitation.
Preserve the original text, normalized input, model version/checksums,
predictions, scores and any NOT_CLASSIFIABLE outcome.

Four types: publication, dataset, software and press/media. Software can arrive
through both research outputs and datasets. Resolution uses only explicit
existing Ricgraph identity: DOI if present, otherwise the Pure-ID used by
the harvester. No fuzzy title matching. Ricgraph 3.5 stores Pure dataset IDs
as PURE_ID_RESOUT; media as PURE_ID_PRESS_MEDIA.
Do not write when targets are missing/ambiguous.

The first trial does not change topics in the production database. A bounded Pure
harvest supplements existing records with --empty_ricgraph no; person and
organization directories are not harvested separately. Normal author links
from the upstream parser remain allowed. The limit and years actually present
are recorded. The dataset download contains multiple years, but the upstream
parser filters the import to 2026. An additional research-output harvest
also gets a configured limit of 200. The first trial shows that upstream
fetches full pages of 500 before checking the limit;
actual counts are therefore reported alongside the configured limit.

Local execution is preferred. Start with bf16 and batch 1 on the available
24-GB GPU; a failed loading or memory test is reported as a limitation.
No automatic cloud upload, quantization or model switch to force a claim of
success. The separate runtime venv may use the existing working CUDA/PyTorch
installation read-only; Transformers and compatible dependencies are pinned
only in that venv. The addon venv and global packages are not changed.
Model code is MIT and weights Apache-2.0 according to upstream; license files
remain with the evaluation checkout.

## Feasibility trial acceptance

- Aim for ten real records per type, selected deterministically. Report
  a shortfall; never fill it with another type or fictional text.
- Check all selected identifiers against Ricgraph read-only.
- Run local classification if weights/dependencies are available;
  record time, errors, input truncation and memory. Do not present an API
  outcome as a local model outcome.
- Also compare with the existing hundred publications if the local
  model works. OpenAlex assignments are a reference, not a gold standard.
- Give a substantive AI assessment per type and leave human review open.
  Assess the primary topic separately from second/third alternatives: softmax scores
  describe competing primary topics, not independent secondary subjects.
- Check repeated runs for deterministic outcomes on a small selection.
- The existing DOI addon must not regress.

## Follow-up product, only after this trial

Add a versioned generic record with target_name/target_value, category,
title, description, venue and source. Make storage, cache and Explorer independent
of DOI, preserving existing DOI state and ownership boundaries. Support
NOT_CLASSIFIABLE explicitly and include the classifier/model catalog in fingerprints.
First test transactions and Explorer on the existing separate test database. Broad
production classification is outside this first trial.
