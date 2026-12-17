# Change 7 — styling the topics page to match Ricgraph Explorer

As requested, the topics page now matches the existing Explorer 3.5. Only the
presentation in `src/ricgraph_topics/explorer/templates/topics.html` was changed.

- The page inherits Open Sans and existing text sizes from Explorer; the custom
  system-ui font choice, maximum page width and different margins are removed.
- Form and results use the same `w3-container`, `w3-card-4` and `w3-responsive`
  structure as upstream cards.
- Search field, checkboxes and action buttons use the existing W3.CSS classes,
  with UU yellow and rounded buttons. Clearing the selection is an outlined action.
- Publications appear in a `w3-table` with a yellow header, like other Explorer
  results. Title/DOI, topics and detail links have separate columns.
- The extra title was removed: the existing Explorer page header already shows Topics.
- Topic selection uses one, two or three columns depending on screen width.
  The search field stays inside the card; wide tables can scroll.

Search behavior, AND selection, detail links, pagination and escaping are preserved.
The shared upstream stylesheet is used directly; no separate theme copy or
modification of the production Explorer is required.

## Verification

Eight existing Explorer/installation tests pass. After restarting only the test
Explorer on 3035, the empty page, two-topic selection and DOI detail page were
checked through HTTP: 200, one page title and the expected publication in the new
table. `git diff --check` passes. Evidence is stored locally in
`.runtime/functional-demo/explorer-style-checks.json`.

The browser tool reported no available browser. Actual visual rendering has
therefore not yet been assessed; styling was aligned with upstream HTML and CSS.
