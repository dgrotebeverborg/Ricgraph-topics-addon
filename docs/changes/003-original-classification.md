# Aanpassing 3 — oorspronkelijke classificatielogica herstellen

Datum: 3 november 2026.

## Aanleiding en afgesproken correctie

Aanpassing 2 week af van de oorspronkelijke repository: alleen het hele abstract
leverde kandidaten, waarna het LLM daaruit koos. De gebruiker heeft gevraagd de
oorspronkelijke logica zorgvuldig als uitgangspunt te nemen en in de add-on onder
te brengen. Deze wijziging herstelt daarom de drie oorspronkelijke routes en hun
scorecombinatie. Er wordt niet beweerd dat deze aanpak aantoonbaar beter is.

## Wat behouden blijft uit de oorspronkelijke code

De referentie is `scripts/make_keywords_from_dois.py`, met name
`classify_abstract_whole`, `classify_abstract_by_sentences`,
`match_llm_topics_to_openalex` en `add_final_keywords_column`.

| Route | Werkwijze |
|---|---|
| Hele abstract | Zoek de vijf OpenAlex-topics met de hoogste cosinusscores. |
| Per zin | Splits op leestekens gevolgd door witruimte. Zoek per zin de beste vijf topics, tel hun scores per topic op en behoud de vijf hoogste totalen. |
| LLM | Vraag het model zelfstandig om onderzoekstermen. Match iedere term via embeddings aan de volledige OpenAlex-catalogus. De beste match telt mee; de beste drie worden bewaard voor inspectie. |
| Combineren | Tel per topic `0,8 × abstractscore + 0,6 × zinstotaal + 1,0 × LLM-matchscore` op. Bewaar maximaal tien topics. |

Zoals in de oude code worden scores vóór de combinatie op twee decimalen afgerond.
De zinscores worden **eerst opgeteld en daarna afgerond**. Bij meerdere verschillende
LLM-termen die op hetzelfde OpenAlex-topic uitkomen, tellen de beste matchscores
allemaal mee. Dubbele LLM-termen worden hoofdletterongevoelig samengevoegd.
De tweede en derde match van een LLM-term tellen niet mee in de eindscore.

Het LLM is in deze standaardmethode dus geen laatste jury die uit een beperkte
kandidatenlijst kiest. Het levert een eigen bron van termen, zoals oorspronkelijk.
De uiteindelijke topics zijn altijd IDs uit de ingelezen OpenAlex-catalogus.

## Bestanden die veranderen

| Bestand | Wijziging |
|---|---|
| `src/ricgraph_topics/classifier.py` | `Classifier` gebruikt weer de drie routes en gewichten. `Classification` bevat nu ook methode, bijdragen per topic, zinsnummers en de LLM-termkoppelingen. |
| `src/ricgraph_topics/embeddings.py` | Nieuwe `ranked()`-methode levert topic-ID én cosinusscore. De eerdere `candidates()`-interface blijft beschikbaar. |
| `src/ricgraph_topics/candidate_classifier.py` | De afwijkende methode uit aanpassing 2 is verplaatst naar `CandidateClassifier`, uitsluitend als expliciet te kiezen vergelijkingsvariant. |
| `scripts/evaluate_topics.py` | Standaard `--method original-fusion`; de eerdere variant is beschikbaar als `--method candidate-llm`. Rapporten vermelden de methode. |
| `tests/test_original_fusion.py` | Tests voor routes, bijdragen, afronding, afkappen van kandidaten, termdubbelen, foutafhandeling en fingerprints. Een test voert de echte oude samenvoegfunctie uit voor een vergelijking. |
| `tests/test_classifier.py`, `tests/test_evaluation.py` | Tests van de eerdere variant blijven bestaan; de evaluatieopdracht test beide methoden en de nieuwe standaard. |
| Ontwerp, implementatieplan en README | Leggen de gebruikerscorrectie en de actuele standaard vast. |

## Bewuste verschillen en hun reden

- **Geen stilzwijgende LLM-fallback.** De oude code vulde bij een LLM-fout of lege
  uitvoer de LLM-kolom met embeddingresultaten. Dat laat dezelfde informatie als
  extra LLM-bewijs meetellen. Nu wordt een fout doorgegeven. Een geldige lege
  termenlijst geeft nul LLM-bijdrage; abstract- en zinscores blijven bestaan.
- **Expliciet zonder LLM werken.** `Classifier(index, None)` gebruikt uitsluitend
  abstract- en zinscores. Dit krijgt een andere fingerprint dan een ingeschakeld
  LLM dat een lege lijst teruggeeft. Er wordt geen LLM-succes geregistreerd.
- **JSON in plaats van komma-gescheiden tekst.** Daarmee kan een term met een
  komma intact blijven en kunnen verkeerde antwoordvormen worden afgewezen.
- **Stabiele IDs in plaats van namen.** Topicnamen kunnen wijzigen. De combinatie
  en de uiteindelijke koppeling gebruiken daarom OpenAlex-IDs.
- **Gelijke scores:** topic-ID bepaalt de volgorde. De oude eindrangschikking
  behield de invoegvolgorde, beginnend met LLM-matches. Bij gelijke scores rond
  positie tien kan daardoor een ander topic worden geselecteerd. De vaste
  tie-break is expliciet en reproduceerbaar.
- **Hele abstract voor het LLM.** De oude code stuurde maximaal 300 woorden. Nu
  wordt tekst niet stilzwijgend afgesneden; te grote invoer krijgt een contextfout.
- **Lokale modellen blijven voorlopig behouden.** Nomic en lokale Ollama vervangen
  de oorspronkelijke MiniLM/Willma-combinatie. Ook gebruikt de huidige topicindex
  naam en beschrijving, in plaats van het oude tekstformaat met hiërarchielabels.
  Dit herstelt de oorspronkelijke rekenwijze, niet bit-voor-bit dezelfde resultaten.

De fingerprint omvat de methode, catalogus/embeddingidentiteit, modeldigest,
LLM-prompt, opties, limieten, gewichten, zinsplitsing en afrondingsregel.
Een resultaat van de vorige methode wordt daardoor niet aangezien voor een
resultaat van de herstelde methode.

## Wat de scores wel en niet betekenen

De score is een gewogen rangschikking, geen waarschijnlijkheid. Door het optellen
kan hij boven 1 uitkomen. Herhaling in een abstract of meerdere vergelijkbare
LLM-termen kan een topic zwaarder laten wegen. Ook de eenvoudige zinsplitsing kan
bij afkortingen een verkeerde grens leggen. Deze eigenschappen zijn bewust niet
tegelijkertijd herontworpen: eerst is de oorspronkelijke werkwijze hersteld.

Er is, net als oorspronkelijk, geen minimale relevantiedrempel vóór de top tien.
Ook zwakke matches kunnen dus worden opgenomen. Dat moet inhoudelijk worden
beoordeeld voordat gewichten, aantallen of drempels gericht worden aangepast.

## Proef en beoordelen

Dezelfde twintig abstracts uit aanpassing 2 zijn opnieuw door Qwen en Nemotron
verwerkt, met dezelfde lokale catalogus en embeddingcache. De vorige resultaten
blijven bewaard. Nieuwe bestanden:

- `.runtime/classification/comparison-fusion.json`: volledige resultaten, inclusief
  afzonderlijke scores en LLM-termkoppelingen.
- `.runtime/classification/review-fusion.md`: leesbare topicvergelijking per DOI,
  inclusief de eerder toegevoegde Nederlandse samenvattingen.
- `.runtime/classification/evaluation-fusion.log`: voortgang en looptijden.

De vorige `review.md` beschrijft de eerdere kandidatenmethode. Beoordelingen daarvan
worden niet automatisch overgenomen op de nieuwe topicselecties.

```bash
.runtime/addon-venv/bin/python scripts/evaluate_topics.py \
  --input .runtime/classification/manifest.json \
  --catalog .runtime/classification/topics.jsonl \
  --cache .runtime/classification/embeddings.json \
  --output .runtime/classification/comparison-fusion-new.json \
  --models qwen3.8:latest nemotron-3.5-lightning:latest \
  --method original-fusion
```

Voor de eerdere variant gebruik je `--method candidate-llm`. Menselijke beoordeling
van beide methoden en een definitieve modelkeuze blijven open; technische uitvoer
is geen bewijs van betere topicrelevantie.

## Verificatie en impact

Eerst faalden twaalf tests op de ontbrekende herstelde logica. Daarna zijn ze
uitgevoerd met de implementatie. Bij de eerste test bleek de handmatig genoteerde
verwachte rangorde fout: 1,31 hoort vóór 1,30. Die verwachting is gecorrigeerd en
een aparte test bevestigt de rangorde met de echte oorspronkelijke functie.
Aanvullende tests beschermen de top-vijf-zinsgrens, afronding na aggregatie en
meerdere LLM-termen die hetzelfde topic treffen.

De onafhankelijke review vond geen belangrijke of kritieke afwijkingen. De
verschillen bij gelijke scores en de vroegere 300-woordlimiet zijn hierboven
expliciet beschreven.

Definitieve resultaten:

- **99 tests geslaagd, 2 overgeslagen** met `python3 -m pytest -q`. De twee
  database-integratietests blijven bewust opt-in; deze wijziging schrijft niets
  naar de graph.
- Ruff-controle en `git diff --check` geslaagd.
- Qwen: **20/20 technisch geslaagd**, mediaan 5,00 seconden per abstract,
  gemiddeld 9,6 eindtopics en 188 verschillende topics over de hele proef.
- Nemotron: **20/20 technisch geslaagd**, mediaan 3,40 seconden per abstract,
  gemiddeld 9,0 eindtopics en 178 verschillende topics over de hele proef.
- Het nieuwe beoordelingsbestand bevat twintig bestaande samenvattingen en
  veertig tabellen met afzonderlijke scorebijdragen. Het oude bestand is behouden.

Deze grotere aantallen topics zijn een gevolg van de herstelde combinatie en
maximaal tien eindtopics; ze zijn geen bewijs van betere dekking of relevantie.
De menselijke beoordeling en definitieve modelkeuze blijven open.

De draaiende Ricgraph-database en Explorer worden door deze wijziging niet
gewijzigd. Er worden nog geen nieuwe topics aan publicaties in de graph gekoppeld.
