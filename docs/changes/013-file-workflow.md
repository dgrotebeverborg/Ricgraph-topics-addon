# 013 — Eerst een resultaatbestand, daarna importeren

## Aanleiding en resultaat

De directe pipeline bood geen afzonderlijke overdrachtsstap om topics eerst te
bekijken. De nieuwe Python-opdrachten `classify` en `import` splitsen dit op.
Classificeren maakt JSON plus leesbare Markdown zonder databaseverbinding.
Importeren gebruikt de opgeslagen selectie zonder opnieuw te classificeren.
De [gebruikershandleiding](../file-workflow.md) beschrijft alle stappen en lokale opdrachten.

## Wijzigingen per onderdeel

1. **Lokale classifier** — `openalex_classifier.py` laadt de gecontroleerde OpenAlex
   v2-gewichten en taxonomie, met vastgelegde preprocessing en hashes. Titel, abstract
   en venue vormen de invoer. Maximaal drie kandidaten worden bewaard; standaard
   wordt alleen het primaire topic geselecteerd. De optionele dependencygroep
   `openalex` bevat de modelbibliotheken; import heeft deze niet nodig.
2. **Harvestinvoer** — `transfer_inputs.py` leest een expliciet nieuw manifest en
   koppelt abstract- en metadata-CSV's op identiteit. Titel-only records blijven
   behouden. Pure-abstract gaat voor OpenAlex-abstract, daarna titel-only invoer.
   Identieke auteurduplicaten worden samengevoegd; conflicten worden geweigerd.
3. **Resultaat en review** — `artifacts.py` bewaart invoer, kandidaten, scores,
   modelherkomst, afkapping en selectie. Export schrijft atomair per bestand en
   overschrijft niets. Alleen `decision` en `selected_topic_ids` mogen wijzigen.
   Alle overige inhoud wordt met een integriteitshash gecontroleerd.
4. **Aparte import** — `transfer.py` valideert eerst het hele bestand, vervolgens
   bestaande targets. Dry-run schrijft niets; herhaling van dezelfde import is
   idempotent. Skip laat eerdere topics intact; include met lege selectie verwijdert
   uitsluitend eigen topicrelaties. Fouten per item geven een gedeeltelijk mislukt
   rapport en exitcode 1; de batch is niet één gezamenlijke transactie.
5. **Graph en Explorer** — `identity.py`, `graph.py` en `explorer/` ondersteunen
   DOI, PURE_ID_RESOUT en PURE_ID_PRESS_MEDIA. Categorie en volledige identifier
   worden gecontroleerd. De extra identifiercontrole voorkomt verwisseling bij
   Ricgraph-sleutels waarin `|` naar `_` is omgezet. Import bewaart artefactdatum en
   hash en weigert oudere exports na een nieuwere import. De Explorer toont ook
   items zonder DOI en behoudt bestaande DOI-links en opmaak.
6. **CLI en documentatie** — `cli.py` biedt twee aparte opdrachten naast de bestaande
   `run`. README verwijst naar de nieuwe handleiding. `run` blijft expliciet de
   legacy-route die direct naar de graph schrijft.

## Verificatie op 12 november 2026

- Volledige testsuite met `RICGRAPH_TEST_MIGRATION_DB=1`: **200 geslaagd**, inclusief
  echte graph/import/Explorer-tests op de afzonderlijke Neo4j-poort 7695.
- `ruff check src/ricgraph_topics tests`: geslaagd.
- Werkelijke GPU-classificatie van 25 proefitems naar JSON en Markdown: geslaagd.
- Productie-dry-run op het originele resultaat vond één categorieverschil bij
  DOI `10.1001/jamanetworkopen.2026.23340`. In een controlekopie is alleen dit
  item op skip gezet; er is geen categorie aangepast om de controle te omzeilen.
- Herhaalde productie-dry-run met die kopie: 25 gelezen, 24 mogelijke writes,
  1 skip, 0 fouten, **0 writes**. Geen productietopicwrites uitgevoerd.
- Regressietest voor de botsende Ricgraph-sleutel faalde vóór de fix en slaagt
  erna, zowel voor importvalidatie als Explorer-opzoeken.
- Tests controleren expliciet dat classificatie geen graph opent, import geen
  model aanroept, review geen onbekende kandidaten kan introduceren en opnieuw
  importeren geen extra wijzigingen oplevert.

Lokale proefbestanden staan in `.runtime/file-workflow-20261112/`: `results.json`,
`results.md`, `results-reviewed.json` en `import-reviewed-final-dry-run.json`.
Deze runtimebestanden zijn niet opgenomen in Git. De reviewkopie bevat een
technische skip, geen inhoudelijke goedkeuring van topics.

## Grenzen

Elke nieuwe classify-opdracht rekent opnieuw; automatische selectie van alleen
gewijzigde invoer is voor deze route nog niet geïmplementeerd. Kies per export een
nieuwe bestandsnaam. De classifier is getest met lokale modelbestanden; modeldownload
is geen onderdeel van deze opdracht. Inhoudelijke kwaliteit per itemsoort vraagt
nog beoordeling, vooral bij weinig tekst. De Explorer-integratie is via Flask
tegen de testdatabase getest; een draaiende server moet na de code-update opnieuw
worden gestart. Er is hiermee geen productie-Explorer uitgerold.
