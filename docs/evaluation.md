# Evaluatie: techniek en inhoud apart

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
