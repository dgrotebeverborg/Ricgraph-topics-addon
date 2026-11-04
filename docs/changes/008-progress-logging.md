# Aanpassing 8 — zichtbare voortgang tijdens topicsverwerking

De CLI gaf voorheen alleen een JSON-eindrapport. Op verzoek logt het Python-programma
nu ook tijdens de verwerking. `cli.py` stelt tijdstempel en logniveau in;
`pipeline.py` meldt per DOI het volgnummer/totaal, classificeren of cachehergebruik,
opslaan, overslaan of het type fout. Abstractteksten en volledige foutpayloads
worden niet gelogd.

Voortgang gaat naar stderr; het JSON-eindrapport blijft op stdout, zodat beide
apart opgeslagen kunnen worden. Bijvoorbeeld vanuit de repository:

```bash
.runtime/addon-venv/bin/python -u -m ricgraph_topics.cli run \
  --config .runtime/practice-100/settings.toml \
  --input .runtime/practice-100/manifest.json \
  > .runtime/practice-100/report.json \
  2> .runtime/practice-100/progress.log
```

In een tweede terminal: `tail -f .runtime/practice-100/progress.log`.
Een reeds gestart Python-proces neemt gewijzigde logging niet vanzelf over.

Verificatie: negen bestaande pipeline- en CLI-tests slagen. Een tweede start
naast de reeds door de gebruiker gestarte 100-publicatierun werd correct geweigerd
door de bestaande writer-lock. Het oorspronkelijke proces is niet onderbroken.
Voor die lopende run is een afzonderlijk, alleen lezend voortgangslog gemaakt:
`.runtime/practice-100/progress-20261104.log`. Dat telt opgeslagen DOI-statussen;
het vervangt niet het eindrapport van de oorspronkelijke run.

## Controle met een tweede batch van 100 publicaties

Een nieuwe selectie bevat 100 bestaande testpublicaties zonder overlap met de
vorige batch. De echte run liet zien dat INFO-meldingen van de Neo4j-driver de
voortgang overspoelden. De CLI zet daarom alleen de `ricgraph_topics`-logger op
INFO; andere libraries houden WARNING en ERROR zichtbaar. Het JSON-eindrapport
blijft gescheiden. Negen pipeline-/CLI-tests slagen ook met deze aanpassing.
De eigen proefrun is onderbroken en hervat om de instelling te activeren;
reeds opgeslagen resultaten worden overgeslagen. De oorspronkelijke log blijft
bewaard als `initial-progress.log` onder `.runtime/practice-100-logging/`.
