# 014 — Topics boven drempel, maximaal vier

Op verzoek is de standaard voor de file-first `classify`-opdracht veranderd van
één hoofdtopic naar **score > 0,10, maximaal vier topics**. Precies 0,10 valt af;
er is geen aanvulling tot vier en geen terugval naar een hoofdtopic bij een lege
selectie. Instelbaar met `--threshold` en `--max-topics` (1–4). De classifier bewaart
vier echte topic-kandidaten; de niet-classificeerbaar-uitkomst verbruikt geen slot.
Als die uitkomst bovenaan staat blijft het record niet classificeerbaar.

De gekozen regel staat onder `provenance.selection_policy` en valt onder de
integriteitscontrole. Oude bestanden met maximaal drie kandidaten blijven
importeerbaar. De generieke artifact-API behoudt zonder expliciete selection_policy
het oude primary-only gedrag. Import neemt uitsluitend de opgeslagen selectie over.
Lege selectie met include verwijdert zoals voorheen bestaande eigen relaties;
skip behoudt ze. De legacy `run`-route is niet aangepast.

## Verificatie op 17 november 2026

- Eerst 16 gerichte testfouten voor ontbrekend gedrag, daarna groen.
- Volledige suite: 205 passed, 18 skipped (bestaande opt-in integratietests).
- Ruff en git diff --check geslaagd; aparte codebeoordeling zonder bevindingen.
- Dezelfde 15 Pure-items opnieuw lokaal op CPU geclassificeerd: 4 datasets,
  1 software-item, 10 media-items. 27 toekenningen: 6 items met één topic,
  7 met twee, 1 met drie en 1 met vier. Geen database-import uitgevoerd.
- Vergelijking staat in workspace-hoofdmap `topics-drempel-010-max4.html`;
  resultaat/rapport/script in `.runtime/threshold-20261117/` van de
  `ricgraph-topics-file-workflow`-worktree.

De proef laat zien dat de drempel veel bijvangst verwijdert, maar ook inhoudelijk
bruikbare neventopics kan uitsluiten. Sommige ongeschikte topics hebben alsnog
een score boven 0,10. Software met alleen een titel blijft onvoldoende beoordeelbaar.
De AI-oordelen zijn kwalitatief; menselijke validatie en productie-uitrol staan open.
