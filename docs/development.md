# Technische afspraken van de add-on

## Graphadapter (aanpassing 4)

- Bestaande DOI vereist: `_key = doi.lower().replace('|', '_') + '|doi'`.
- OpenAlex-topicidentiteit volgt bestaande graph: `value=T123`,
  `name=OPENALEX_TOPIC`, `_key=t123|openalex_topic`. De volledige OpenAlex-URL
  is het stabiele topic-ID in de add-on.
- Gedeelde topicnodes worden hergebruikt. Alleen nieuwe nodes krijgen de gewone
  Ricgraph-properties; bestaande namen/comments/bronnen worden niet vervangen.
  Eigen label `RicgraphTopicsTopic` en properties `_rt_topic_id`, `_rt_name` en
  `_rt_name_lower` ondersteunen eigen weergave en naamupdates.
- Alleen `LINKS_TO`-relaties met `_rt_owner=ricgraph-topics-addon/v1` behoren
  aan de add-on. Beide richtingen worden opgeslagen volgens Ricgraph-gebruik.
  Andere relaties worden nooit verwijderd; ook gedeelde topicnodes blijven staan.
- DOI-properties `_rt_fingerprint`, `_rt_topic_ids`, `_rt_revision`, `_rt_method`
  en `_rt_model_digest` beschrijven alleen de laatst geslaagde eigen verwerking.
  Er worden geen abstracts of LLM-termen in de graph opgeslagen.
- Vervangen van eigen relaties en status gebeurt in één Neo4j-transactie.
  Een eigen controlnode serialiseert korte schrijftansacties. Vergelijking met
  de gelezen fingerprint én revisie voorkomt overschrijven van een nieuwere run,
  ook bij geforceerde herclassificatie met dezelfde fingerprint.
- Eigen constraints hebben een `ricgraph_topics_`-prefix; er worden geen globale
  constraints aan bestaande Ricgraph-labels toegevoegd. De adapter controleert
  dubbele sleutels en weigert onduidelijke identiteit.
- `get_state` controleert ook of de eigen heen- en terugrelaties nog overeenkomen
  met de opgeslagen topiclijst. Een ontbrekende materialisatie kan vanuit de
  classificatiecache worden hersteld.
- Integratietests zijn opt-in, lezen `.runtime/test-db.json`, accepteren alleen
  poort 7695 en controleren dat de database-identiteit verschilt van de bron.
