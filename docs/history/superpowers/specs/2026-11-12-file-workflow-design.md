# File first, separate import

The user has approved classification to a file, optional review, and separate
import without a new model call. The standalone addon must support publications,
datasets, software and press/media with DOI or Pure-ID.

## Behavior

`classify --input <manifest> --model-dir <dir> --model-manifest <json>
--taxonomy <json> --output <result.json> [--review <review.md>]` reads explicitly
specified harvest files and uses the locally tested OpenAlex v2 classifier.
This command does not open a database. Existing output is not overwritten.
An atomic JSON result is the transfer format; Markdown is a readable view.

`import --input <result.json> --ricgraph-ini <ini> [--dry-run]` reads and validates
the entire file before graph mutations. No Torch/Ollama/model calls or additional
catalog download on this path. Dry-run checks targets and writes nothing.
Only existing, unique nodes with a matching category are updated.
Repeating the import yields unchanged; an older artifact must not roll back a
more recently imported result. Existing Pure source priority, transaction checks
and ownership boundaries still apply. An error for each graph target is reported;
other validated records may proceed. Error exit code on partial failure.

## Result and review

Schema `ricgraph-topics-results/v1`: UTC created_at, model/input provenance and
records with name/value/category/source/title/abstract/venue, candidates with id,
name, description and score, selected_topic_ids, decision (include/skip), status,
truncation information. The immutable part gets a SHA256 integrity value;
only decision and selected_topic_ids may be changed for review.
The selection must be a unique subset of the stored candidates. By default,
select only the primary topic: OpenAlex scores represent competing primary topics.
NOT_CLASSIFIABLE selects nothing; explicitly importing this removes only
old addon assignments. decision=skip leaves graph state entirely intact.
No authenticity claim for the hash: it checks file consistency.

## Input and identity

New manifest `ricgraph-topics-input/v1` with `sources:[{source, files, metadata_files}]`.
`files` are the abstract CSVs; `metadata_files` provide TITLE/NAME/VALUE/CATEGORY
from the same harvest. Title-only metadata records remain visible as such.
Existing old manifests continue to work through the existing run command.
No fuzzy resolution or automatic DOI/Pure-ID deduplication between nodes.
Normalize DOI, validate Pure-ID as UUID; allowed names are DOI,
PURE_ID_RESOUT, PURE_ID_PRESS_MEDIA. As in Ricgraph, dataset export uses
PURE_ID_RESOUT. Reject conflicting content within the same source before inference;
source priority for the same identity: Pure abstract, OpenAlex abstract,
Pure title-only, OpenAlex title-only. Duplicate author rows with
identical content are merged. Resolve relative paths against the manifest directory.

## Boundaries

The old run remains for compatibility, clearly described as direct import.
No automatic production rollout or broad production classification. Real
model trial on the existing 25 items and graph/import/Explorer on the separate database
7695. Production database read-only for target dry-run. Explorer now shows
generic items and retains existing DOI detail URLs and formatting.
