# Aanpassing 12 — plan en haalbaarheidsproef voor meerdere itemtypen

Op 11 november 2026 vroeg de gebruiker een plan en daarna tests voor topics op
Pure-publicaties, datasets, software en media-items, met toestemming om Ricgraph
te harvesten. Het [ontwerp](../superpowers/specs/2026-11-11-multitype-topics-design.md)
en [uitvoeringsplan](../superpowers/plans/2026-11-11-multitype-topics.md) scheiden
de haalbaarheidsproef van de latere productuitbreiding.

## Wat is uitgevoerd?

- Upstream OpenAlex v2 onderzocht en vastgezet op commit
  `98df3b96c36128819075dd86949c9f18411fab40`.
- De gepubliceerde benchmark gereproduceerd uit opgeslagen voorspellingen. Dit
  controleert het upstream-evaluatiescript, niet onze lokale classificatiekwaliteit.
- Een Pure-harvest uitgevoerd op de bestaande lokale Ricgraph, met
  `--empty_ricgraph no --organization UU --year_first 2026 --year_last 2026`.
  Alleen datasets en pers/media zijn ingeschakeld; exitcode 0. Normale
  auteurkoppelingen van de parser zijn bijgewerkt, geen aparte directoryharvest.
- De ingestelde grens van 200 blijkt geen harde grens: upstream haalt hele pagina's
  van 500 op. Werkelijk gedownload: 245 datasets en 500 mediarecords. De dataset-
  import filtert vervolgens op 2026. Deze paginering is niet in productcode gewijzigd.
- De bestaande 2026 research-outputexport gecombineerd met de nieuwe invoer.
  Deterministische selectie: 10 publicaties, 4 unieke datasets, 1 software-item,
  10 media-items. Het software-item heeft alleen een titel, geen abstract.
- De selectie is beperkt tot beschreven items, behalve de expliciete software-
  titelproef. Van de 413 ondersteunde media-items hebben 381 geen beschrijving
  en zijn daarom niet in deze selectie opgenomen. In de research-outputexport
  zijn ook 290 journal articles en één dataset zonder beschrijving uitgesloten.
  Deze selectie ondersteunt dus geen kwaliteitsclaim over alle geharveste items.
- Alle 25 name/value-identiteiten bestaan uniek in Ricgraph. Bij 24 komt ook de
  categorie overeen. DOI `10.1001/jamanetworkopen.2026.23340` is in Pure een
  journal article en in de graph een review. Er is geen automatische correctie gedaan.
- Bestaande addon-suite: **142 passed, 12 skipped**. De overgeslagen tests zijn
  opt-in/integratiecontroles; dit is geen volledige live-Exploreracceptatie.
- CUDA met een kleine willekeurige Qwen3-architectuur gecontroleerd. Dit bewijst
  dat de runtime het modeltype kan uitvoeren, niet dat de volledige gewichten passen.

## Lokale modelproef

De echte modelproef is gestart als apart proces en was bij het schrijven van dit
verslag nog de 15.227 GB modelbestanden aan het downloaden. De actuele toestand
staat in `.runtime/multitype-20261111/probe-status.json`; de log in `probe.log`.
Er wordt pas geladen nadat elk bestand overeenkomt met de SHA256 uit het
upstream-manifest. De download ondersteunt hervatten en beperkte retries.

Na verificatie voert de runner automatisch uit:

1. Het originele bf16-model laden, batchgrootte 1, op de 24-GB NVIDIA GPU.
2. De 25 proefitems classificeren, met tijd en afkapping per record.
3. Drie records herhalen en exacte uitkomsten vergelijken.
4. Twee negatieve controles: lege tekst en alleen `data.csv` als titel.
5. De eerdere honderd publicaties classificeren en het hoofdtopic vergelijken
   met de bewaarde OpenAlex-toekenningen. Dit is overeenkomst, geen accuracy.
6. `review.md`, `summary.json` en de status bijwerken; fouten blijven zichtbaar.

De runner schrijft geen topics naar Ricgraph en stuurt geen bronteksten naar een
externe classificatiedienst. Alleen gewichten/dependencies worden gedownload.
Een eigen runtime-venv gebruikt PyTorch 2.11.0+cu130 read-only uit de bestaande
installatie, met lokaal gepinde Transformers 4.57.6. De addon-omgeving en globale
packages zijn niet gewijzigd. De eerst begonnen volledige afzonderlijke
dependencydownload is gestopt om de bestaande werkende CUDA-stack te hergebruiken.

Voortgang bekijken vanuit de repository:

```bash
cat .runtime/multitype-20261111/probe-status.json
tail -f .runtime/multitype-20261111/probe.log
```

Na stoppen of falen hervatten, mits het vorige proces niet meer draait:

```bash
.runtime/multitype-20261111/model-runtime/bin/python -u \
  .runtime/multitype-20261111/run_probe.py
```

## Wat kunnen we nog niet concluderen?

De inhoudelijke kwaliteit van de nieuwe lokale classifier is nog niet beoordeeld.
Een softwaretitel zonder beschrijving is geen bruikbare basis om kwaliteit voor
software in het algemeen vast te stellen. Sommige mediabeschrijvingen bevatten
alleen een URL, en sommige datasetbeschrijvingen bevatten nog gecodeerde HTML.
De proef bewaart die beperkingen en verzint geen aanvullende informatie.

De OpenAlex-classifier leest maximaal 4.000 abstracttekens en 384 tokens van de
samengestelde invoer. Afkapping wordt gerapporteerd. Zijn tweede/derde topics zijn
alternatieve hoofdtopics met een softmaxscore; ze zijn niet onafhankelijk als
relevante nevenonderwerpen gevalideerd.

De huidige product-addon en Explorer zijn nog DOI-gebaseerd. Ondersteuning voor
Pure-ID's, generieke records en de nieuwe classifier is beschreven in fase 5 van
het plan en nog niet geïmplementeerd. Technische modeluitvoering, inhoudelijke
beoordeling en een werkende end-to-end integratie blijven afzonderlijke criteria.

## Bronnen en lokale bewijzen

- [Upstream v2](https://github.com/ourresearch/openalex-topic-classification/tree/98df3b96c36128819075dd86949c9f18411fab40/v2)
- [Modelinvoer en reproduceerbaarheid](https://github.com/ourresearch/openalex-topic-classification/blob/98df3b96c36128819075dd86949c9f18411fab40/v2/REPRODUCE.md)
- Private runmap: `.runtime/multitype-20261111/`, inclusief `selection.json`,
  `provenance.json`, `harvest/receipt.json`, `addon-tests.log`, `process.json`,
  `prepare.py`, `run_probe.py`, ruwe harvestbestanden en afgeleide invoer.

Een afzonderlijke review controleerde de proefscripts. Naar aanleiding daarvan
zijn de uitgesloten items expliciet geteld en krijgen voorspellingen een run-ID.
Een gerichte controle bevestigt dat een herstart oude voorspellingen niet als
nieuwe resultaten toont en dat een fout ook de samenvattingsstatus bijwerkt,
met behoud van eerdere technische checks. Deze controle staat lokaal in
`check_reporting.py`.

Code MIT; modelgewichten Apache-2.0 volgens upstream. De releasecatalogus wordt
voor de klassevolgorde gebruikt; onze oudere lokale catalogus bepaalt die niet.
