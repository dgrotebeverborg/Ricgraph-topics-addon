# Change 11 — substantive AI assessment of the 100 topic lists

As requested, Codex assessed the content of all one hundred articles in
`.runtime/review-100-20261104/review.md`. Two judgments were added per article:
one for the full OpenAlex list and one for our full list, each with a specific
explanation of relevance and ranking. Existing human assessment fields remain open.

## Method and meaning

The assessment uses the complete displayed abstract and assigned topics.
When a topic name was ambiguous, its description in the local catalog was
consulted. This matters: for example, the “Topic Modeling” cluster also includes
machine translation and pretrained language models. Reading a label literally
can therefore lead to an unjustified negative judgment.

- **Appropriate:** the central content is covered and the topics are mostly supported.
- **Partly appropriate:** a relevant core, but clearly incorrect domains,
  insufficiently supported extra topics or a major ranking error.
- **Inappropriate:** incorrect subjects dominate and the core is insufficiently represented.

Articles were assessed in three separate groups, followed by a check of the
explanations, borderline cases and consistency. This is a qualitative AI assessment,
not human validation, an inter-rater measurement or a gold standard. Full publications
were not read. The limited assessment basis was noted for very short or title-like abstracts.

## Outcome

| Full list | Appropriate | Partly appropriate | Inappropriate |
|---|---:|---:|---:|
| OpenAlex | 91 | 9 | 0 |
| Our topics | 5 | 92 | 3 |

These counts are not measured accuracy and do not compare equal numbers of topics:
OpenAlex supplies three topics per article, while our method supplies up to ten.
Longer lists offer more opportunities for irrelevant additions. Composite scores
were not used as evidence of relevance.

Our lists often contain a useful core, but also subjects from other disciplines.
For article 5, bankruptcy prediction ranks first for a study of clinical DVT
prediction models. The judgment there is partly appropriate because statistics,
DVT and machine learning in healthcare are represented. For articles 31, 86 and
87, the incorrect focus dominates so strongly that our entire list was rated
inappropriate. In this assessment, OpenAlex lists are usually more focused, but
also contain insufficiently supported secondary topics.

## Files and checks

Individual judgments are stored locally in `assessments.json`; `render.py` reads
them when generating `review.md`, so rerendering preserves the AI judgments.
`summary.json` contains counts, assessment basis, pending human assessment and
the updated Markdown checksum. Full abstracts and assessments remain in the
ignored runtime directory.

Checked: one hundred unique DOIs with associated article numbers, two hundred
substantive judgments, one hundred article anchors and one hundred open human
assessment blocks. All existing article content through the topic lists, scores
and processing times has remained exactly the same. The previously removed
literal source blocks were not restored.

The classifier, harvest input and Ricgraph storage were not modified or rerun.
This change adds only the assessment and documentation.
