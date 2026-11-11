# Topics voor Pure-publicaties, datasets, software en media

## Doel en opdracht

De gebruiker vraagt een plan en daarna tests en geeft toestemming om Ricgraph te
harvesten. De addon blijft een zelfstandig Python-programma. Het eerste resultaat
is een reproduceerbare haalbaarheidsproef met echte bronrecords, voordat de
nieuwe classifier en meerdere identifiers als productfunctionaliteit worden ingebouwd.

## Ontwerp

Gebruik titel, abstract/beschrijving en echte bronnaam als invoer voor de
gepubliceerde OpenAlex v2-classifier. Geen verzonnen beschrijvingen en geen
instructies uit broninhoud uitvoeren. Ontbrekende tekst is een gemeten beperking.
Bewaar de originele tekst, genormaliseerde invoer, modelversie/checksums,
voorspellingen, scores en eventuele NOT_CLASSIFIABLE-uitkomst.

Vier typen: publicatie, dataset, software en pers/media. Software kan zowel via
research outputs als via datasets binnenkomen. Resolutie gebruikt uitsluitend
expliciete bestaande Ricgraph-identiteit: DOI indien aanwezig, anders de door
de harvester gebruikte Pure-ID. Geen fuzzy titelmatch. Pure dataset-ID's worden
door Ricgraph 3.5 als PURE_ID_RESOUT opgeslagen; media als PURE_ID_PRESS_MEDIA.
Bij ontbrekende/ambigue targets wordt niet geschreven.

De eerste proef wijzigt geen topics in de productiedatabase. Een begrensde Pure-
harvest vult bestaande records aan met --empty_ricgraph no; personen- en
organisatiedirectories worden niet afzonderlijk geharvest. Normale auteurkoppelingen
van de upstream-parser blijven toegestaan. De limiet en werkelijk aanwezige jaren
worden vastgelegd. De dataset-download bevat meerdere jaren, maar de import wordt
door de upstream-parser op 2026 gefilterd. Een aanvullende research-outputharvest
krijgt eveneens een ingestelde limiet van 200. Uit de eerste proef blijkt dat
upstream hele pagina's van 500 ophaalt voordat de limiet wordt gecontroleerd;
de werkelijke aantallen worden daarom naast de ingestelde limiet gerapporteerd.

Lokaal uitvoeren heeft voorkeur. Start met bf16 en batch 1 op de beschikbare
24-GB GPU; een mislukte laad- of geheugentest wordt als beperking gerapporteerd.
Geen automatische cloud-upload, quantisatie of modelwissel om een succesclaim te
forceren. De aparte runtime-venv mag de bestaande werkende CUDA/PyTorch-installatie
read-only gebruiken; Transformers en compatibele dependencies worden uitsluitend
in die venv gepind. De addon-venv en globale packages worden niet gewijzigd.
Modelcode MIT en gewichten Apache-2.0 volgens upstream; licentiebestanden
blijven bij de evaluatiecheckout.

## Acceptatie van de haalbaarheidsproef

- Streef naar tien echte records per type, deterministisch geselecteerd. Rapporteer
  een tekort; vul nooit met een ander type of fictieve tekst aan.
- Controleer alle geselecteerde identifiers read-only tegen Ricgraph.
- Voer lokale classificatie uit indien gewichten/dependencies beschikbaar zijn;
  registreer tijd, fouten, invoerafkapping en geheugen. Geen API-uitkomst als lokale
  modeluitkomst presenteren.
- Vergelijk aanvullend met de bestaande honderd publicaties, indien het lokale
  model werkt. OpenAlex-toekenningen zijn een referentie, geen gouden standaard.
- Geef een inhoudelijk AI-oordeel per type en houd menselijke beoordeling open.
  Beoordeel hoofdtopic apart van de tweede/derde alternatieven: softmaxscores
  beschrijven concurrerende hoofdtopics, geen onafhankelijke nevenonderwerpen.
- Controleer herhaling op deterministische uitkomsten voor een kleine selectie.
- De bestaande DOI-addon mag niet regressief veranderen.

## Vervolgproduct, pas na deze proef

Voeg een versieerbaar generiek record toe met target_name/target_value, categorie,
titel, beschrijving, venue en bron. Maak opslag, cache en Explorer onafhankelijk
van DOI, met behoud van bestaande DOI-state en eigenaarafbakening. Ondersteun
NOT_CLASSIFIABLE expliciet en koppel classifier/modelcatalogus aan fingerprints.
Test eerst transacties en Explorer op de bestaande aparte testdatabase. Een brede
productieclassificatie valt buiten deze eerste proef.
