# 015 — Grotere proef met softwarebeschrijvingen

Op 17 november 2026 is de inhoudelijke proef uitgebreid tot 60 nieuwe identiteiten:
20 datasets, 20 softwarepakketten met beschrijving en 20 media-items. De lokale
OpenAlex v2-classifier draaide op CPU, met score strikt > 0,10 en maximaal vier
topics. Voor alle 20 softwarepakketten is tevens een titel-only controle uitgevoerd:
80 classificaties in totaal. Geen database benaderd of topics geïmporteerd.

## Invoer en betekenis

De datasets en media komen uit de bestaande openbare Pure-harvestbestanden.
Pure-softwarevermeldingen in de lokaal onderzochte jaren bevatten geen abstracts.
Daarom zijn publieke UU-softwarebeschrijvingen uit de Research Software Directory
opgehaald: 46 van 64 softwarevermeldingen hadden een beschrijving; 20 zijn bewust
over toepassingsgebieden gespreid. RSD staat expliciet als bron geregistreerd.

Na uitsluiten van eerdere proefitems en weinig tekst bleven 148 datasets en
22 media-items over. Een deterministische selectie op lexicale spreiding koos
20 per groep. De dataset-bronjaartallen zijn niet gefilterd (2016–2027). Dit is
geen willekeurige of representatieve steekproef. Identiteiten overlappen niet met
de vorige 15-itemproef; verwante dataversies en onderwerpen kunnen wel voorkomen.
Het Pure-label dataset bevat soms ook scripts of een presentatie.

Dit is een **experimentele inhoudelijke cohort**, geen importklaar resultaat.
De productie-invoerlezer ondersteunt RSD nog niet rechtstreeks. Zeven software-
items hebben in de gekozen bron geen concept-DOI en worden als RSD_SLUG herkend.
Graph-identiteiten en categorieën zijn voor deze proef niet gecontroleerd.

## Resultaat

86 topictoekenningen: 39 items met één topic, 17 met twee, 3 met drie, 1 met vier.
Bij 6 items is de modelinvoer op tokens afgekapt. Er wordt niet aangevuld tot vier.

| AI-oordeel over geselecteerde lijst | Passend | Deels passend | Niet passend | Niet beoordeelbaar |
|---|---:|---:|---:|---:|
| Datasets | 15 | 4 | 0 | 1 |
| Software met beschrijving | 13 | 7 | 0 | 0 |
| Media | 9 | 10 | 0 | 1 |

Software met alleen titel: 2 passend, 4 deels passend, 14 niet passend. Volgens
de kwalitatieve AI-beoordeling voegt de beschrijving bij 17 pakketten betere
onderwerpdekking toe; 2 blijven gelijk en 1 is onbeslist. Een lege titel-only
selectie telt daarbij als onvoldoende onderwerpdekking, niet als een verkeerde
topictoekenning. Er is geen gemeten accuracy of menselijke gouden standaard.

Eerst zijn verwachte onderwerpen uit de brontekst genoteerd, vervolgens zijn de
selecties en alle 240 kandidaten beoordeeld aan de hand van de clusterbeschrijvingen.
Software en media zijn afzonderlijk beoordeeld; de datasets door de hoofdagent.
De hoofdagent controleerde volledigheid en de concrete toelichtingen bij alle items.
Dit is geen interbeoordelaarsmeting. Menselijke beoordeling blijft open.

## Bevindingen

- Betekenisvolle softwarebeschrijvingen voorkomen onder meer de filmassociatie bij
  Yoda en kunstassociaties bij minimism. Domein en functie worden veel beter zichtbaar.
- Een topicnaam kan misleiden: de concrete clusterbeschrijving blijkt soms veel
  smaller dan het label. Hoge modelkans maakt zo'n cluster niet vanzelf relevant.
- Vooral media houden te specifieke historische of geografische nevenclusters,
  zoals Polen bij Utrechtse wijk-/woningbouwonderwerpen.
- Een vaste drempel kan ook bruikbare neventopics verwijderen. De proef ondersteunt
  gebruik als voorstel met controle, nog geen automatische productie-import.

## Bestanden en verificatie

In de workspace-hoofdmap: `topics-proef-60-items.html`, met filters voor type en
AI-oordeel, zoekveld, volledige brontekst en de softwarevergelijking.
Private runmap: `.runtime/expanded-review-20261117/` met selectie, bronhashes,
RSD-snapshot, modelherkomst, voorspellingen, per-groepbeoordelingen,
`review-summary.json`, `verification.json` en reproduceerbare scripts.

Gecontroleerd: 60 unieke genormaliseerde identiteiten zonder eerdere proefidentiteiten;
exacte bronbeschrijvingen en inputhashes; openbare Pure-visibility; 80 voorspellingen;
strikte drempel/maximaal vier; 60 AI-oordelen; 60 HTML-kaarten; lokale links en
JavaScript-syntaxis. Geen productcode gewijzigd voor deze proef en geen claims
over een nieuwe live graph-/Exploreracceptatietest.
