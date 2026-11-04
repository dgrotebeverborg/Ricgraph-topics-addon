# Aanpassing 11 — inhoudelijke AI-beoordeling van de 100 topiclijsten

Op verzoek zijn alle honderd artikelen in
`.runtime/review-100-20261104/review.md` inhoudelijk beoordeeld door Codex.
Per artikel zijn twee oordelen toegevoegd: één over de volledige OpenAlex-lijst
en één over onze volledige lijst, telkens met een concrete toelichting op de
relevantie en rangschikking. De bestaande menselijke beoordelingsvelden blijven open.

## Werkwijze en betekenis

De beoordeling gebruikt het volledige getoonde abstract en de toegewezen topics.
Bij twijfel over een topicnaam is de beschrijving in de lokale catalogus
geraadpleegd. Dat is belangrijk: het cluster “Topic Modeling” omvat bijvoorbeeld
ook machinevertaling en pretrained taalmodellen. Een letterlijk gelezen label
kan daardoor een onterecht negatief oordeel opleveren.

- **Passend:** de centrale inhoud is gedekt en de topics zijn overwegend gedragen.
- **Deels passend:** een relevante kern, maar duidelijke verkeerde domeinen,
  onvoldoende onderbouwde extra topics of een belangrijke rangschikkingsfout.
- **Niet passend:** verkeerde onderwerpen domineren en de kern is onvoldoende
  vertegenwoordigd.

De artikelen zijn in drie afzonderlijke groepen beoordeeld, gevolgd door een
controle van de toelichtingen, twijfelgevallen en consistentie. Dit is een
kwalitatieve AI-beoordeling, geen menselijke validatie, interbeoordelaarsmeting
of gouden standaard. De volledige publicaties zijn niet gelezen. Bij zeer korte
of titelachtige abstracts is de beperkte beoordelingsbasis benoemd.

## Uitkomst

| Volledige lijst | Passend | Deels passend | Niet passend |
|---|---:|---:|---:|
| OpenAlex | 91 | 9 | 0 |
| Onze topics | 5 | 92 | 3 |

Deze aantallen zijn geen gemeten nauwkeurigheid en geen vergelijking bij een
gelijk aantal topics: OpenAlex levert drie topics per artikel, onze methode
maximaal tien. Langere lijsten bieden meer gelegenheid voor bijvangst. De
samengestelde scores zijn niet als bewijs voor relevantie gebruikt.

Onze lijsten bevatten vaak een bruikbare kern, maar ook onderwerpen uit andere
vakgebieden. Bij artikel 5 staat faillissementsvoorspelling bovenaan een studie
over klinische DVT-voorspelmodellen. Het oordeel is daar deels passend, omdat
statistiek, DVT en machine learning in de zorg wel vertegenwoordigd zijn.
Bij artikelen 31, 86 en 87 domineert de verkeerde focus zo sterk dat onze hele
lijst niet passend is beoordeeld. De OpenAlex-lijsten zijn in deze beoordeling
meestal gerichter, maar bevatten ook onvoldoende gedragen neventopics.

## Bestanden en controle

De individuele oordelen staan lokaal in `assessments.json`; `render.py` leest
deze bij het genereren van `review.md`, zodat opnieuw renderen de AI-oordelen
behoudt. `summary.json` bevat de aantallen, beoordelingsbasis, openstaande
menselijke beoordeling en bijgewerkte Markdown-checksum. De volledige abstracts
en beoordelingen blijven in de genegeerde runtime-map.

Gecontroleerd: honderd unieke DOI's met bijbehorende artikelnummers, tweehonderd
inhoudelijke oordelen, honderd artikelankers en honderd open menselijke
beoordelingsblokken. Alle bestaande artikelinhoud tot en met de topiclijsten,
scores en verwerkingstijden is exact gelijk gebleven. De eerder verwijderde
letterlijke bronblokken zijn niet teruggeplaatst.

De classifier, harvestinvoer en Ricgraph-opslag zijn niet gewijzigd of opnieuw
uitgevoerd. Deze aanpassing voegt uitsluitend de beoordeling en documentatie toe.
