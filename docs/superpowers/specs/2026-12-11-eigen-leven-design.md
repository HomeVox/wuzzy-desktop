# Wuzzy krijgt een eigen leven

## Waarom
Wuzzy voelt nu als een rij losse animaties: elke minuut een dobbelsteenworp, zonder geheugen. De wens: hij gedraagt zich alsof het scherm **zijn wereld** is. Hij volgt een eigen plan, heeft stemmingen die lang blijven hangen en vindt er iets van als zijn wereld verandert. Hij draait niet om de gebruiker: meldingen en herinneringen brengt hij wel, daarna gaat hij verder met zijn eigen plan.

Uniek ten opzichte van bestaande bureaubladdiertjes (Shimeji, Desktop Goose, DeskPets, AI-praatmaatjes): een eigen plan van minuten, bouwen met echte vensters, stemmingen die uren duren, een wereld die hij onthoudt, en dat allemaal zonder AI-model.

## Doelen
- **Behoeftes** die langzaam schuiven: energie, verveling, nieuwsgierigheid en nestdrang.
- **Gevoelens in drie lagen:**
  - opwelling: seconden, een clip;
  - stemming: een half uur tot uren, zakt langzaam weg;
  - dagkleur: per dag.
- **Plannen** van meerdere stappen, die hij afmaakt. Na een onderbreking (melding, oppakken, schudden, muziek) gaat hij verder met de volgende stap.
- **Vensters zijn terrein en bouwmateriaal:**
  - erop klimmen, eraf vallen;
  - verschuiven, verplaatsen, verkleinen;
  - een trap bouwen van twee vensters en die beklimmen;
  - een kamer met eigen getekende spullen op zijn thuisplek.
- **Reageren op de wereld:**
  - een nieuw venster maakt hem nieuwsgierig;
  - een venster waarop hij stond of waarmee hij bouwde verdwijnt of wordt verschoven: verbaasd, boos of verdrietig, afhankelijk van zijn stemming;
  - zijn kamer wordt opgeruimd: hij vindt dat erg en richt hem later opnieuw in;
  - geschud worden: boos, en hij blijft een tijd knorrig.
- **Weer uit het Windows-widgetpaneel:** als het paneel opengaat, leest hij het weer mee. Het weer kleurt zijn dag.
- **Geheugen over herstarts:** behoeftes, stemming, dagkleur, thuisplek, kamer, bezochte plekken en weer.
- **Zichtbaar in het bedieningsvenster:** stemming, plan en stap.

## Niet-doelen (deze ronde)
- Kladblok-dagboek en schildersdoek: fase 2. Eerst uitproberen of Kladblok tekst accepteert zonder focus te pakken.
- Een AI-model dat plannen bedenkt.
- Bestanden of mappen op het echte bureaublad aanraken.

## Anti-doelen
- **Nooit** het venster waarin de gebruiker de laatste 2 minuten werkte verplaatsen of verkleinen.
  - Eigen invulling: elke invoer (toetsenbord of muis) maakt het voorgrondvenster 120 s taboe. Dat is veilig, want typen is een deelverzameling van alle invoer.
- Nooit vensters bewegen terwijl de muisknop ingedrukt is. Nooit gemaximaliseerde vensters bewegen.
- Geen merkbare extra CPU. Het brein rekent 1× per seconde en gebruikt de vensterlijst die al elke 0,65 s wordt gescand.
- Geen Tamagotchi: hij vraagt niet om verzorging.

## Aanpakken
- **A. Eigen brein met behoeftes, stemmingen en plannen — gekozen.** Licht, voorspelbaar en testbaar.
- B. Een lokaal AI-model kiest plannen. Valt af: zwaar, traag en onvoorspelbaar met echte vensters.
- C. De dobbelsteen weegt naar stemming. Valt af: blijven losse clips.

## Ontwerp
- **`mind.py`:** de klasse `Mind`, pure logica zonder Windows-calls.
  - Behoeftes, stemming (naam, sterkte, halfwaardetijd) en dagkleur.
  - `feel(event)` verwerkt gebeurtenissen.
  - `choose_plan(facts)` weegt plannen.
  - Opslaan en laden naar `%LOCALAPPDATA%\Wuzzy Desktop\mind.json`.
  - Bij het laden wordt de verstreken tijd verrekend: wie een nacht uit stond, is uitgerust.
- **`plans.py`:** de klasse `Planner`, die stappen uitvoert via bestaande pet- en world-functies. De stapsoorten:
  - `walk_to x`
  - `play clip seconden`
  - `climb hwnd`
  - `move_window hwnd doel`
  - `place soort x`
  - `nap seconden`
  - `idle seconden`
  - `emote`

  Mislukt een stap (venster weg, taboe), dan reageert hij met een emotie en gaat het plan naar de volgende stap of stopt het.
- **Plannen:**
  - **dutje:** op zijn thuisplek of op een hoog venster.
  - **verkennen:** naar een plek waar hij lang niet was, rondkijken.
  - **uitkijken:** op een hoog venster klimmen, telescoop.
  - **trap bouwen:** twee vensters trapsgewijs zetten en beklimmen.
  - **kamer inrichten:** kussen, lampje en plantje neerzetten op de thuisplek.
  - **thuis hobby:** lezen, koffie, plantje of knutselen.
  - **ruimte maken:** een groot venster opzij schuiven of verkleinen.
  - **spelen.**
  - **rondhangen:** de bestaande idle-reeksen, met clips gekozen naar stemming.
- **Wereldwacht** in de Planner:
  - vergelijkt de vensterlijst met de vorige keer: nieuw, weg of verschoven;
  - houdt zijn bouwwerken bij;
  - meldt gebeurtenissen aan `Mind`.
- **Typ-taboe:** de Planner houdt per venster bij wanneer het voorgrondvenster was terwijl er invoer was.
- **`windows.py`:**
  - `move_window(h, left, top, width, height)` corrigeert voor de onzichtbare rand.
  - `foreground_window()`.
- **`world.py`:** `start_window` accepteert een gekozen venster en een doelrechthoek. `window_act` interpoleert positie en grootte.
- **`pet.py`:**
  - In idle neemt de Planner het over van `choose_spontaneous` (de oude logica blijft voor `auto=False` en als terugval).
  - Hij kan op een gekozen venster klimmen (`climb_window(h)`).
  - Een dutje wekt niet bij gebruikersinvoer.
- **`props.py`:** nieuwe getekende spullen voor de kamer (kussen, lampje, plantje), zonder vervaltijd.
- **`wuzzy.py`:**
  - Mind en Planner koppelen; elke 30 s en bij afsluiten opslaan.
  - Statusregel "Stemming · Plan".
  - Schakelaars "Eigen plannen" en "Mag met vensters bouwen" (beide standaard aan).
  - Menu-item "Zijn kamer opruimen".
- **Weer:**
  - Is `widgetboard.exe` het voorgrondproces, dan draait er één keer `read_widgets.ps1` op de achtergrond.
  - Dat script leest via UI Automation tekst met "°", en de omschrijving wordt herkend (regen, zon, bewolkt, sneeuw, onweer, mist).

## Aan de bouwer overgelaten
- Exacte gewichten en tijdconstanten. Afstemmen met een simulatie van 8 uur in tests.
- Welke clips bij welke stemming horen.
