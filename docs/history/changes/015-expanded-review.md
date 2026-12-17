# 015 — Larger trial with software descriptions

On 17 November 2026, the substantive trial was expanded to 60 new identities:
20 datasets, 20 software packages with descriptions and 20 media items. The local
OpenAlex v2 classifier ran on CPU, with a score strictly > 0.10 and up to four
topics. A title-only control was also performed for all 20 software packages:
80 classifications in total. No database was accessed and no topics were imported.

## Input and meaning

Datasets and media come from the existing public Pure harvest files. Pure software
entries in the locally investigated years contain no abstracts. Public UU software
descriptions were therefore retrieved from the Research Software Directory:
46 of 64 software entries had a description; 20 were deliberately spread across
application areas. RSD is explicitly recorded as the source.

After excluding earlier trial items and items with little text, 148 datasets and
22 media items remained. A deterministic selection based on lexical diversity
chose 20 per group. Dataset source years were not filtered (2016–2027). This is
not a random or representative sample. Identities do not overlap with the previous
15-item trial; related data versions and subjects may still occur. The Pure dataset
label sometimes also includes scripts or a presentation.

This is an **experimental substantive cohort**, not an import-ready result.
The production input reader does not yet support RSD directly. Seven software
items have no concept DOI in the chosen source and are identified as RSD_SLUG.
Graph identities and categories were not checked for this trial.

## Result

86 topic assignments: 39 items with one topic, 17 with two, 3 with three, 1 with
four. Model input was truncated by tokens for 6 items. There is no filling up to four.

| AI judgment of selected list | Appropriate | Partly appropriate | Inappropriate | Not assessable |
|---|---:|---:|---:|---:|
| Datasets | 15 | 4 | 0 | 1 |
| Software with description | 13 | 7 | 0 | 0 |
| Media | 9 | 10 | 0 | 1 |

Software with title only: 2 appropriate, 4 partly appropriate, 14 inappropriate.
According to the qualitative AI assessment, descriptions improve subject coverage
for 17 packages; 2 remain the same and 1 is undecided. An empty title-only selection
counts as insufficient subject coverage here, not as an incorrect topic assignment.
There is no measured accuracy or human gold standard.

Expected subjects were first noted from the source text, then selections and all
240 candidates were assessed using cluster descriptions. Software and media were
assessed separately; datasets were assessed by the lead agent. The lead agent
checked completeness and specific explanations for every item. This is not an
inter-rater measurement. Human assessment remains open.

## Findings

- Meaningful software descriptions prevent, among other things, film associations
  for Yoda and art associations for minimism. Domain and function become much clearer.
- A topic name can mislead: the specific cluster description sometimes proves
  much narrower than its label. A high model probability does not automatically
  make such a cluster relevant.
- Media in particular retain overly specific historical or geographical secondary
  clusters, such as Poland for Utrecht neighborhood/housing subjects.
- A fixed threshold can also remove useful secondary topics. The trial supports
  use as a proposal requiring review, not yet automatic production import.

## Files and verification

In the workspace root: `topics-proef-60-items.html`, with type and AI judgment
filters, a search field, full source text and the software comparison.
Private run directory: `.runtime/expanded-review-20261117/` with selection,
source hashes, RSD snapshot, model provenance, predictions, per-group assessments,
`review-summary.json`, `verification.json` and reproducible scripts.

Checked: 60 unique normalized identities without earlier trial identities;
exact source descriptions and input hashes; public Pure visibility; 80 predictions;
strict threshold/up to four; 60 AI judgments; 60 HTML cards; local links and
JavaScript syntax. No product code changed for this trial and no claims of a
new live graph/Explorer acceptance test.
