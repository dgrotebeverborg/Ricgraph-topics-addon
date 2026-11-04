# Aanpassing 9 — Pure en OpenAlex als abstractbron

## Wat verandert

Het zelfstandige topicsprogramma accepteert nu abstract-CSV's van zowel Pure als
OpenAlex. De bestaande OpenAlex-manifesten blijven geldig. Een gecombineerd
manifest noemt beide bronnen en hun expliciete bestanden:

```json
{
  "conflicts": "skip",
  "sources": [
    {"source": "pure", "files": ["pure/pure_resout_abstracts-2026-UU.csv"]},
    {"source": "openalex", "files": ["openalex/openalex_abstracts-2026-UU.csv"]}
  ]
}
```

Voor dezelfde DOI heeft een bruikbaar Pure-abstract voorrang. Ontbreekt het,
dan wordt OpenAlex gebruikt. De volgorde van bronnen in het manifest verandert
niets aan deze keuze. Pure HTML wordt omgezet naar tekst, inclusief HTML-entiteiten
en alineagrenzen. De topics blijven gestandaardiseerde OpenAlex-topics, ook als het
abstract uit Pure komt.

Bestanden worden niet automatisch gezocht buiten de opgegeven lijst. Een lege
bronlijst blijft een lege invoerbron. Een mislukte harvest is geen geldige lege
harvest: gebruik de gecombineerde lijst pas nadat beide harvests zijn gecontroleerd.

## Dubbele en conflicterende DOI's

Identieke records binnen een bron worden samengevoegd. Verschillende abstracts of
categorieën voor dezelfde DOI binnen één bron geven standaard een fout, zoals
voorheen. Met expliciet `"conflicts": "skip"` worden alle records voor die DOI
uit **beide** bronnen uitgesloten en gerapporteerd. Een conflicterende Pure-DOI
valt dus niet willekeurig terug op OpenAlex. Oude resultaten in de graph worden
hierdoor niet verwijderd.

De echte Pure-export voor 2026 bevatte zo'n conflict voor
`10.1093/jncimonographs/lgag003`. Daarom gebruikt het voorbereide runmanifest de
expliciete skip-optie. De onbewerkte harvestbestanden blijven bewaard.

De huidige add-on koppelt op DOI. Pure-records met alleen `PURE_ID_RESOUT` worden
met `unsupported_name` gemeld. Er worden geen verzonnen DOI's of nieuwe
publicatienodes aangemaakt.

## Herhaalruns en provenance

`AbstractRecord.source` wordt meegenomen in de fingerprint. De graphstatus bevat
nu `_rt_abstract_source`, in dezelfde transactie als topicrelaties en overige
verwerkingsstatus. Hierdoor invalideert de eerste verwerking met deze versie de
oudere, nog bronloze fingerprints eenmaal.

Een OpenAlex-only run overschrijft geen eerder Pure-resultaat, ook niet met
`--reprocess`. Dit wordt apart geteld als `source_protected`. Voor herstel van
ontbrekende Pure-relaties is de Pure- of gecombineerde invoer nodig. De graphadapter
controleert deze voorrang ook transactioneel tegen gelijktijdige writers.

## Bestanden

- `models.py`: abstractbron, invoerpaden, uitgesloten DOI's en aantallen.
- `inputs.py`: manifestvalidatie, Pure-tekstnormalisatie, bronkeuze en conflictbeleid.
- `cli.py`: beschermt ook alle bestanden in gecombineerde manifesten tegen
  overlappende cachepaden; rapporteert bronverdeling, conflicten en verdrongen records.
- `pipeline.py` en `graph.py`: loggen/bewaren van de bron en behoud van Pure-resultaten.
- `harvest.py` en `scripts/run_harvest_and_topics.py`: optionele `--source pure`;
  passend standaardpatroon en bron in het manifest. Dit is de single-source
  convenience-wrapper; gebruik voor beide bronnen samen het gecombineerde manifest.
- Tests voor beide volgordes, HTML, ontbrekende abstracts, binnenbronconflicten,
  uitsluiting over bronnen, manifestvalidatie, padbescherming, wrapper en graphstatus.

## Verificatie

Nieuwe gedragsgevallen zijn eerst falend getest en daarna geïmplementeerd.
154 tests slagen inclusief de database-integratietests. Ook een batch met uitsluitend
conflicten vermeldt de uitgesloten DOI’s in het eindrapport; dit is na review toegevoegd.
De echte Pure-CSV is met de CLI gevalideerd; input is dus niet alleen tegen
synthetische fixtures getest. Een onafhankelijke reviewer bevestigde de noodzaak
van het conflictbeleid en vond geen andere belangrijke problemen in bronprioriteit,
fingerprints, invoerpadbescherming of transactionele broncontrole.

De operationele harvestresultaten en definitieve testuitkomst staan in
[harvest-2026.md](../harvest-2026.md). De classificatiemethode en Explorer-opmaak
zijn in deze aanpassing niet gewijzigd.
