# Topicselectie boven drempel

De gebruiker kiest score **> 0,10**, maximaal vier topics, in plaats van één
hoofdtopic of altijd drie. Geen model of taxonomie wijzigen. De file-first route
maakt een selectie uit maximaal vier echte topic-kandidaten; de sentinel telt
niet als topic en blijft bij de hoogste score `not_classifiable` opleveren.
Geen score boven de drempel betekent een lege selectie, zonder fallback.

De CLI krijgt `--threshold` (standaard 0.10) en `--max-topics` (standaard 4,
geheel getal 1–4). Alleen eindige drempels tussen 0 en 1 zijn geldig. Bewaar de
selectieregel in provenance. De generieke artifact-API behoudt zonder expliciete
selectieregel het eerdere primary-only gedrag voor bestaande aanroepers.
Oude resultaatbestanden blijven leesbaar; nieuwe bestanden mogen vier kandidaten
bevatten. Handmatige review blijft alleen decision/selected_topic_ids wijzigen.

Alternatieven: altijd top 1 is te beperkt; altijd top 3 voegt aantoonbaar verkeerde
onderwerpen toe. De gekozen drempel is een praktische proefregel, geen gemeten
relevantiegrens: modelkansen blijven kansen voor alternatieve hoofdtopics.

Herhaal de CPU-proef met dezelfde 15 items en maak in de workspace-hoofdmap een
HTML-bestand met gekozen en afgewezen kandidaten, naast de vorige varianten.
Geen database-import. Bij lege include-selectie blijft de bestaande importsemantiek
gelden: eigen topicrelaties worden verwijderd; dit moet zichtbaar blijven.

Goedgekeurde functionele keuze: gebruikersberichten van 17 november 2026,
“> treshold … max 4” en “>0,1”. Implementatiedetails zijn keuzes van de agent.
