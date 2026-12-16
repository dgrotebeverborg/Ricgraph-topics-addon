# Ricgraph Topics Add-on

Assign OpenAlex topics to research outputs and explore them in Ricgraph Explorer.

- **Install.** For the setup used at Utrecht University, use the `feat/noninvasive-explorer` branch with Python 3.11+ and Ricgraph 3.5. Install the classifier in its own environment and the Explorer integration in Explorer’s environment. [Installation commands](docs/topics-guide.md#install-the-add-on)
- **Process.** Classify Pure or OpenAlex harvest records, review the proposed topics if needed, then import the selected assignments. The standard classifier uses OpenAlex v2. The UU MiniLM run compared abstracts and individual sentences with topic descriptions and selected up to four topics.
- **Explorer.** The importer links research outputs to topic nodes in Neo4j. Explorer reads those links when you open or refresh the Topics page. You can search by topic or combine topics to find outputs that share them.

**History.** David Grote Beverborg and Daan Romijn developed the original prototype at Utrecht University. This repository builds on it with a standalone classifier, a separate import step and Explorer integration. [Original project](https://github.com/UtrechtUniversity/ricgraph-topics-HUgrad-winter2025-2026)

[Full guide — installation, classification, import and Explorer integration](docs/topics-guide.md)
