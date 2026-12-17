# Change17 — install Explorer integration from the add-on only

The earlier blueprint hook edited `ricgraph_explorer.py`. It has been replaced by
an add-on launcher plus an owned systemd-user drop-in. Installing and enabling the
add-on leaves the Ricgraph repo and original service file unchanged. Removing the
drop-in restores the original start command.

The launcher loads the stock Topics module, supplies the add-on blueprint in memory,
then calls the stock Explorer factory. Integration explicitly supports the current
Ricgraph3.5 source layout. It requires no model dependencies for browsing. The
installer preserves the existing Python interpreter and uvicorn bind/logging settings;
unsupported commands are refused rather than guessed.

The page checks for imported add-on topic assignments per request. Without them,
only upstream page chrome is rendered; after an import, the existing search,
AND-selection, detail and pagination UI appears automatically. No classifier or
graph-writing code is called on this browsing path.

Tests cover original source/service preservation, idempotent install and owned-only
removal, unsupported versions/commands, symlinked units and systemd specifiers, plus
an empty→populated→empty graph simulation in one running app. The previous native
Ricgraph patch is not part of this solution and is restored on the server.
