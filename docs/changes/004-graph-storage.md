# Aanpassing 4 — topics veilig opslaan in Ricgraph

De gebruiker heeft de inhoudelijke beoordeling uitgesteld en gevraagd eerst de
verdere werking te bouwen. Deze stap bewaart resultaten bij bestaande publicaties.

## Verandering

- `identity.py` volgt de Ricgraph-sleutelconventie voor DOI en OPENALEX_TOPIC.
- `graph.py` leest de bestaande Ricgraph-ini en gebruikt de Neo4j-driver. Nieuwe
  topicnodes zijn gewone Ricgraph-nodes; bestaande topics worden hergebruikt.
- Alleen eigen `LINKS_TO`-relaties worden in beide richtingen vervangen.
  Andere relaties en bestaande gedeelde nodeproperties blijven behouden.
- Relaties en verwerkingsstatus worden in één transactie opgeslagen. Een eigen
  locknode serialiseert korte schrijftansacties; fingerprint plus revisie voorkomt
  overschrijven van een intussen vernieuwde classificatie.
- Een lege classificatie wordt expliciet opgeslagen. Een onbekende DOI of
  onduidelijke topicsleutel geeft een fout. Geen nieuwe publicaties aanmaken.
- De statuscontrole detecteert ontbrekende of dubbele eigen relaties, zodat een
  volgende run de materialisatie kan herstellen vanuit de cache.

Het volledige gegevensmodel staat in [development.md](../development.md).
Er worden geen abstracts of gegenereerde LLM-termen in de graph opgeslagen.

## Verificatie en impact

Zes echte Neo4j-integratietests slagen op de afzonderlijke testdatabase, waaronder
rollback na het verwijderen van oude relaties, behoud van externe relaties,
naamwijziging met stabiele identiteit en afwijzen van stale updates met dezelfde
fingerprint maar een andere revisie. De database-identiteit wordt vóór testen
vergeleken met de oorspronkelijke database. Testfixtures worden opgeruimd.

De tests zijn opt-in via `RICGRAPH_TEST_MIGRATION_DB=1`. De draaiende database op
7687 is niet gewijzigd; deze verificatie gebruikte alleen de testinstance op 7695.

## Aanvullende controle tijdens ketenintegratie

Een extra regressietest verwijdert de DOI vanuit een gelijktijdige harvest tussen
het lezen en opslaan. De adapter controleert nu ook het aantal daadwerkelijk
opgeslagen DOI-statussen. Een verdwenen DOI geeft een fout en rollback, nooit een
onterechte succesmelding of achtergebleven nieuwe topicnodes. Zeven graphadaptertests
slagen, inclusief dit scenario. De gedeelde testfixture staat nu in `conftest.py`.
