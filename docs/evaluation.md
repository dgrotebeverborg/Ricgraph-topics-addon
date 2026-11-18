# Evaluatie: techniek en inhoud apart

## Actuele status — 17 november 2026

De huidige route gebruikt de lokale OpenAlex v2-classifier met score > 0,10 en
maximaal vier topics. De [grotere AI-proef](changes/015-expanded-review.md) omvat
60 nieuwe items en 20 extra software-titelcontroles. Daarna zijn op verzoek
[8.946 items met 12.751 toekenningen naar Ricgraph geschreven](changes/016-bulk-import-2026.md).
De import en herhaalcontrole zijn technisch geslaagd; menselijke inhoudelijke
validatie en visuele browseracceptatie zijn niet afgerond. Er is geen live
Explorer-server gestart voor deze import. De onderstaande eerdere evaluaties
beschrijven de ontwikkeling en de legacy-classificatie.

## Eerdere evaluaties

Op verzoek van de gebruiker is de menselijke beoordeling van de topics uitgesteld.
Er is geen inhoudelijke winnaar tussen Qwen en Nemotron vastgesteld. De eerdere
vergelijking met twintig abstracts per model en de oorspronkelijke fusie staat
in [aanpassing 3](changes/003-original-classification.md). Het private
`.runtime/classification/review-fusion.md` bevat per DOI de samenvatting, topics en
LLM-termen. Beoordelingen door een mens staan nog open; er zijn geen beoordeelaars
of beoordeelde twijfelgevallen te rapporteren.

De huidige functionele proef gebruikt drie bestaande test-DOI's met abstracts van
OpenAlex, de lokale catalogus van 4516 topics en Qwen met Nomic-embeddings.
Fingerprints, modeldigests, selectie en runrapporten zijn bewaard onder
`.runtime/functional-demo/`. Dit is een technische proef, geen representatieve
kwaliteitsmeting: drie eerste classificaties, nul LLM-aanroepen bij herhaling,
herstel vanuit cache en zichtbare AND-resultaten in de Explorer.

Voordat een definitieve modelkeuze wordt gemaakt, beoordeelt de gebruiker de
passendheid van beide modellen op dezelfde abstracts. De productieve topicsuitrol
is nog niet uitgevoerd. Visuele browseracceptatie staat eveneens nog open; echte
HTTP-, template- en databasecontroles zijn wel uitgevoerd.

## Nieuwe vergelijking met OpenAlex — 4 november 2026

Op verzoek is een nieuwe set van 100 publicaties samengesteld, met 50 Pure- en
50 OpenAlex-abstracts uit de 2026-harvest, zonder overlap met eerdere proefsets.
De beoordeling vergelijkt de door OpenAlex toegekende topics met onze Qwen-uitkomsten.
Per DOI staan de bronlinks en het oorspronkelijke geharveste abstract in
`.runtime/review-100-20261104/review.md`. Dit is de nieuwe beoordelingsset; de
oude twintig-artikelenvergelijking blijft bewaard als eerdere modelproef.

De leesweergave bevat het abstract met alleen HTML en overtollige witruimte
verwijderd. De afzonderlijke letterlijke bronblokken zijn op vervolgverzoek uit
het Markdown-bestand verwijderd; de oorspronkelijke waarden blijven lokaal bewaard.
Alle menselijke oordelen blijven open. Zie [aanpassing 10](changes/010-review-100.md)
voor selectie, methode en reproduceerbaarheid.

De nieuwe run is afgerond: 100/100 geslaagd, nul fouten. Het bestand bevat 300
OpenAlex-toekenningen en 969 eigen toekenningen; dit verschil in aantallen is
geen kwaliteitsmaat. Alle oorspronkelijke abstractwaarden zijn tegen hun exacte
harvestrij gecontroleerd.

Op vervolgverzoek heeft Codex alle honderd volledige topiclijsten beoordeeld
op basis van de abstracts, met cataloguscontrole bij twijfel over topiclabels.
De AI-oordelen en toelichtingen staan per artikel in hetzelfde Markdown-bestand.
OpenAlex: 91 passend, 9 deels passend, 0 niet passend. Onze methode: 5 passend,
92 deels passend, 3 niet passend. Dit is geen gemeten nauwkeurigheid of menselijke
validatie; de lijsten verschillen bovendien in lengte. Menselijke beoordeling
blijft open. Zie [aanpassing 11](changes/011-ai-review-100.md) voor de rubric,
bevindingen en verificatie.
