# Bestand eerst, import apart

De gebruiker heeft uitvoering goedgekeurd van classificeren naar bestand, optionele
controle, en aparte import zonder nieuwe modelaanroep. De zelfstandige addon moet
publicaties, datasets, software en pers/media met DOI of Pure-ID ondersteunen.

## Gedrag

`classify --input <manifest> --model-dir <dir> --model-manifest <json>
--taxonomy <json> --output <result.json> [--review <review.md>]` leest expliciet
opgegeven harvestbestanden en gebruikt de lokaal geteste OpenAlex v2-classifier.
Deze opdracht opent geen database. Bestaande output wordt niet overschreven.
Een atomair JSON-resultaat is het overdrachtsformaat; Markdown is een leesweergave.

`import --input <result.json> --ricgraph-ini <ini> [--dry-run]` leest en valideert
het hele bestand vóór graphmutaties. Geen Torch/Ollama/modelaanroep of extra
catalogusdownload op dit pad. Dry-run controleert targets en schrijft niets.
Alleen bestaande, unieke nodes met passende categorie worden bijgewerkt.
Herhalen geeft ongewijzigd; een ouder artefact mag een nieuwer geïmporteerd resultaat
niet terugdraaien. Bestaande Pure-bronprioriteit, transactiecontrole en eigenaar-
afbakening blijven gelden. Een fout per graph-target wordt gerapporteerd; andere
gevalideerde records mogen doorgaan. Fout exitcode bij gedeeltelijke mislukking.

## Resultaat en controle

Schema `ricgraph-topics-results/v1`: UTC created_at, model/input-provenance en
records met name/value/category/source/title/abstract/venue, candidates met id,
naam, beschrijving en score, selected_topic_ids, decision (include/skip), status,
afkapinformatie. Het onveranderlijke deel krijgt een SHA256-integriteitswaarde;
alleen decision en selected_topic_ids mogen voor review worden gewijzigd.
Selectie moet een unieke subset van de opgeslagen kandidaten zijn. Standaard
alleen het hoofdtopic selecteren: OpenAlex-scores zijn concurrerende hoofdtopics.
NOT_CLASSIFIABLE selecteert niets; expliciete import hiervan verwijdert alleen
oude addon-toekenningen. decision=skip laat graphstate volledig intact.
Geen authenticiteitsclaim voor de hash: het is een controle op bestandsconsistentie.

## Invoer en identiteit

Nieuw manifest `ricgraph-topics-input/v1` met `sources:[{source, files, metadata_files}]`.
`files` zijn de abstract-CSV's; `metadata_files` leveren TITLE/NAME/VALUE/CATEGORY
uit dezelfde harvest. Titel-only metadatarecords blijven als zodanig zichtbaar.
Bestaande oude manifesten blijven via de bestaande run-opdracht werken.
Geen fuzzy resolutie of automatische DOI/Pure-ID-ontdubbeling tussen nodes.
DOI normaliseren, Pure-ID als UUID valideren; toegestane namen DOI,
PURE_ID_RESOUT, PURE_ID_PRESS_MEDIA. Dataset-export gebruikt zoals Ricgraph
PURE_ID_RESOUT. Conflicterende inhoud binnen dezelfde bron weigeren vóór inference;
Bronprioriteit bij dezelfde identiteit: Pure-abstract, OpenAlex-abstract,
Pure titel-only, OpenAlex titel-only. Dubbele auteurregels met
identieke inhoud worden samengevoegd. Relatieve paden tegen manifestdirectory.

## Grenzen

De oude run blijft voor compatibiliteit, duidelijk beschreven als directe import.
Geen automatische productie-uitrol of brede productieclassificatie. Echte
modelproef op de bestaande 25 items en graph/import/Explorer op aparte database
7695. Productiedatabase alleen read-only voor target-dry-run. De Explorer toont
nu generieke items en behoudt bestaande DOI-detail-URL's en opmaak.
