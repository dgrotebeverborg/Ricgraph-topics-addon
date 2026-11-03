# Aanpassing 5 — hervatbare verwerking na een harvest

## Verandering en reden

De CLI verwerkt nu een expliciet OpenAlex-manifest naar bestaande DOI-nodes in
Ricgraph. `--dry-run` blijft uitsluitend invoercontrole. Een lege huidige batch
verwerkt niets, ook wanneer oudere exports op schijf staan.

- `pipeline.py` vergelijkt abstract- en pipelinefingerprint met de graphstatus.
  Ongewijzigde, volledig opgeslagen resultaten worden overgeslagen. Gewijzigde
  invoer, modellen, catalogus of classifierinstellingen worden opnieuw verwerkt.
- `cache.py` bewaart classificaties in SQLite, apart van Ricgraph. Na een
  graphheropbouw of ontbrekende relaties kunnen resultaten worden teruggezet
  zonder nieuwe classificatie. Een cache-entry bewijst geen geslaagde graphcommit.
- `locking.py` voorkomt twee gelijktijdige writers met dezelfde cache op Linux.
  De graphadapter controleert daarnaast revisies bij iedere transactie.
- `runtime.py`, `config.py` en `cli.py` verbinden configuratie, Ollama, cache en
  graph. Fouten worden per DOI gerapporteerd; eerdere geslaagde DOI's blijven staan.
  `--reprocess` omzeilt zowel de skip als de classificatiecache.
- `embeddings.py` laadt vectors pas wanneer classificatie nodig is. Een volledig
  ongewijzigde run bouwt dus ook een ontbrekende embeddingcache niet opnieuw op.
- Configuratie weigert overlappende invoer-, uitvoer- en lockpaden, inclusief
  symlinks en bestaande hardlinks. De Git-ignore voor privéconfig is beperkt tot
  `/config.py`, zodat de package-module `src/ricgraph_topics/config.py` wordt geleverd.
- `harvest.py` en `scripts/run_harvest_and_topics.py` draaien elke harvest in een
  nieuwe map. Alleen na exitcode 0 volgt topicsverwerking van de CSV's uit die map.
  Commands gebruiken argumentlijsten; de wrapper interpreteert geen shellcode.

Rapporten bevatten afzonderlijk `unchanged`, `succeeded`, `failed`, `conflicts`,
`cache_hits`, `classification_calls` en `model_calls`. Die laatste teller telt
logische LLM-chataanroepen, geen embeddingaanroepen, metadatarequests of retries.
Modelmetadata wordt wel opgevraagd om de actuele fingerprints te bepalen.

## Verificatie

Unit- en integratietests dekken herhaling, gewijzigde invoer, nieuwe DOI's,
cacheherstel, fouten vóór/na graphcommit, writer-lock en geforceerde verwerking.
De padcontroles en uitgestelde embeddingopbouw zijn na review met regressietests
gecontroleerd. Een volledige heropbouw is met een kleine geïsoleerde graphfixture
getest; de volledige geharveste testdatabase is daarvoor niet gewist.

Een echte lokale Qwen-run met drie bestaande testpublicaties gaf:

| Run | Graphupdates | Overgeslagen | Cacheherstel | LLM-aanroepen |
|---|---:|---:|---:|---:|
| Eerste verwerking | 3 | 0 | 0 | 3 |
| Identieke herhaling | 0 | 3 | 0 | 0 |
| Herstel na verwijderen van eigen relaties voor één DOI | 1 | 2 | 1 | 0 |

Ook zonder bestaand embeddingcachebestand bleef de herhaalrun op nul LLM-aanroepen
en werd geen embeddingcache gemaakt. De wrapper is getest met een lokaal command
met harvestvorm dat CSV's oplevert, en met een lege vervolgrun. Er is in deze stap
geen volledige externe harvest of topicsrun op de productiedatabase uitgevoerd.
Private bewijsbestanden staan in `.runtime/functional-demo/`.
