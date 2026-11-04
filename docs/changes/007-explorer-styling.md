# Aanpassing 7 — topicspagina in de stijl van Ricgraph Explorer

Op verzoek sluit de topicspagina aan bij de bestaande Explorer 3.5. Alleen de
presentatie in `src/ricgraph_topics/explorer/templates/topics.html` is aangepast.

- De pagina erft Open Sans en de bestaande tekstmaten uit Explorer; de eigen
  system-ui-lettertypekeuze, maximale paginabreedte en afwijkende marges vervallen.
- Formulier en resultaten gebruiken dezelfde `w3-container`, `w3-card-4` en
  `w3-responsive`-structuur als de upstream-kaarten.
- Zoekveld, checkboxes en actieknoppen gebruiken de bestaande W3.CSS-klassen,
  met UU-geel en afgeronde knoppen. De selectie wissen is een omlijnde actie.
- Publicaties staan in een `w3-table` met gele tabelkop, zoals de andere
  Explorer-resultaten. Titel/DOI, topics en detailverwijzingen hebben eigen kolommen.
- De extra titel is verwijderd: de bestaande Explorer-paginakop toont al Topics.
- Topicselectie verdeelt zich over één, twee of drie kolommen naargelang de
  schermbreedte. Het zoekveld blijft binnen de kaart; brede tabellen kunnen scrollen.

Zoekgedrag, AND-selectie, detailverwijzingen, paginering en escaping blijven behouden.
De gedeelde upstream-stylesheet wordt rechtstreeks gebruikt; er is geen eigen
kopie van het thema of aanpassing van de productieve Explorer nodig.

## Verificatie

Acht bestaande Explorer-/installatietests slagen. Na herstart van alleen de
test-Explorer op 3035 zijn de lege pagina, twee-topicselectie en DOI-detailpagina
via HTTP gecontroleerd: 200, één paginatitel en de verwachte publicatie in de nieuwe
tabel. `git diff --check` slaagt. Bewijs staat lokaal in
`.runtime/functional-demo/explorer-style-checks.json`.

De browsertool meldde geen beschikbare browser. De daadwerkelijke visuele rendering
is daarom nog niet beoordeeld; de stijl is afgestemd op de upstream HTML en CSS.
