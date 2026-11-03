# Aanpassing 6 — topics bekijken in Ricgraph Explorer 3.5

## Verandering en reden

De afgesproken eerste versie is beschikbaar op `/topicspage/`: topics zoeken en
selecteren, publicaties vinden die aan **alle** geselecteerde topics voldoen, en
per DOI de toegekende topics bekijken. Personen en organisaties maken geen deel
uit van deze add-onpagina.

- `explorer/queries.py` leest uitsluitend eigen topicverbindingen, met parameters,
  begrensde resultaten en stabiele paginering op de Ricgraph-sleutel.
- `explorer/views.py` valideert maximaal tien selecties en de selectiegebonden
  paginacursor. De template escaped titels en topicnamen. Publicaties linken ook
  naar de gewone Ricgraph-detailpagina en de DOI.
- `explorer/integration.py` gebruikt de bestaande Ricgraph-verbinding en
  Explorer-paginakop/-voet. Pagina's roepen geen classificatiemodel aan.
- `scripts/install_explorer_addon.py` vervangt één blueprint-import door een
  optionele hook. Het controleert versie 3.5 en de verwachte broncode, bewaart een
  backup en is herhaalbaar. De patch staat ook in `integration/`.
- Packageconfig levert de HTML-template mee en declareert Flask en Neo4j.

De verwerking blijft een zelfstandig package/proces. De Explorer heeft een kleine
versiegebonden integratiehook nodig om de eigen pagina te tonen; zonder geïnstalleerd
package gebruikt die hook de oorspronkelijke Ricgraph-pagina.

## Verificatie en huidige omgeving

Flask-tests controleren selectie, zoeken, escaping, foutmeldingen, details en
cursorvalidatie. Echte Neo4j-tests controleren AND-doorsnede, paginering en de
keten classificatie → graph → Explorer → cacheherstel.

De geïnstalleerde test-Explorer op <http://127.0.0.1:3035/topicspage/> is via echte
HTTP-requests gecontroleerd: homepage, topiczoeken, AND-resultaat en DOI-details
geven 200 en tonen de verwachte publicatie. Een visuele browsercontrole was niet
beschikbaar: de browsertool bood geen browser aan. Er wordt dus geen visuele
acceptatie geclaimd.

De productieve Explorer op 3030 heeft deze hook niet gekregen. De inhoudelijke
kwaliteit van de toegekende topics is op verzoek van de gebruiker uitgesteld.
Zie [operations.md](../operations.md) voor installatie en herhalen.
