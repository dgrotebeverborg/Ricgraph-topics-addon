# Add-on integration without Ricgraph source changes

User correction: Ricgraph stays as supplied. Installing this topics repository and linking the Explorer server service makes topics appear once imported into the graph. User explicitly selected service integration over pip-install-only hooks. Undo the earlier native-core deployment; retain all data and artifacts.

The add-on supplies a launcher. Before importing the upstream app it supplies the add-on blueprint through the original topics module's in-memory attribute. No upstream files are patched. The installer creates an owned systemd-user drop-in outside Ricgraph, preserving the original service file, interpreter, host, port and logging. Removing the drop-in restores the original startup command.

Check for add-on topic assignments on every request. No assignments means only ordinary page chrome; topics imported later enable the existing UI without another restart or inference. Browsing never loads model packages or writes graph schema/data.

Support the installed Ricgraph3.5 and uvicorn launch shape explicitly; reject unsupported commands before writing. No global monkeypatch, sitecustomize, pth hook or vendored upstream code. All reusable changes belong in this add-on repo.
