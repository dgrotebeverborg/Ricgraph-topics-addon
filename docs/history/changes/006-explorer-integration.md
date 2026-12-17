# Change 6 — viewing topics in Ricgraph Explorer 3.5

## Change and reason

The agreed first version is available at `/topicspage/`: search and select topics,
find publications matching **all** selected topics, and view assigned topics per
DOI. People and organizations are outside the scope of this add-on page.

- `explorer/queries.py` reads only topic relationships owned by the add-on, using
  parameters, bounded results and stable pagination by Ricgraph key.
- `explorer/views.py` validates a maximum of ten selections and the selection-bound
  page cursor. The template escapes titles and topic names. Publications also
  link to the ordinary Ricgraph detail page and the DOI.
- `explorer/integration.py` uses the existing Ricgraph connection and Explorer
  page header/footer. Pages do not call a classification model.
- `scripts/install_explorer_addon.py` replaces one blueprint import with an optional
  hook. It checks version 3.5 and the expected source code, keeps a backup and is
  repeatable. The patch is also in `integration/`.
- Package configuration includes the HTML template and declares Flask and Neo4j.

Processing remains a standalone package/process. Explorer needs a small
version-specific integration hook to display the add-on page; without the
installed package, that hook uses the original Ricgraph page.

## Verification and current environment

Flask tests check selection, search, escaping, error messages, details and cursor
validation. Real Neo4j tests check the AND intersection, pagination and the chain
classification → graph → Explorer → cache restoration.

The installed test Explorer at <http://127.0.0.1:3035/topicspage/> was checked
through real HTTP requests: homepage, topic search, AND result and DOI details
return 200 and display the expected publication. A visual browser check was not
available: the browser tool offered no browser. Visual acceptance is therefore
not claimed.

The production Explorer on 3030 did not receive this hook. Assessment of the
substantive quality of assigned topics has been postponed at the user's request.
See [operations.md](../../operations.md) for installation and repeat runs.
