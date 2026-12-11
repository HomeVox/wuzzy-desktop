# Wuzzy Desktop

Dubbelklik op **Start Wuzzy.cmd**. Wuzzy verschijnt boven de taakbalk, op 75% van zijn grootte.

Er is alleen Wuzzy: geen menu en geen bedieningsvenster. Alles staat aan:
- zijn eigen plannen;
- bouwen met vensters;
- reageren op muziek;
- komen bij meldingen en herinneringen;
- het weer.

- Klik kort op hem voor een reactie. Houd de muisknop ingedrukt om hem op te pakken. Laat je hem los, dan landt hij op een vensterrand of het bureaublad.
- Schud je het venster waar hij op staat, dan valt hij eraf.
- **Afsluiten:** klik op het kleine Wuzzy-icoon bij de klok (eventueel onder het pijltje ^) en kies *Wuzzy afsluiten*.
- **Op bezoek** (standaard): Wuzzy is meestal weg en komt elke 20 minuten zo'n 5 minuten langs. Een melding of herinnering roept hem meteen op.

Wie wil, kan in `%LOCALAPPDATA%\Wuzzy Desktop\settings.json` nog een paar dingen met de hand aanpassen:
- `presence`: "Op bezoek" of "Altijd";
- `visit_every` en `visit_length`, in minuten;
- `pace`: "Rustig", "Standaard" of "Actief";
- `motion_speed`;
- `notify_text`: true toont de tekst van meldingen op zijn bordje.

## Zijn eigen leven

Wuzzy behandelt het scherm als zijn wereld en volgt zijn eigen plan:
- **Behoeftes** schuiven langzaam: energie, verveling, nieuwsgierigheid en de wens voor een eigen plek.
- **Stemmingen** blijven een half uur tot uren hangen: tevreden, blij, ondernemend, nieuwsgierig, verveeld, knorrig, verdrietig of slaperig. Elke dag heeft ook een eigen kleur. Wat hij weet, onthoudt hij in `mind.json`, ook na afsluiten.
- **Plannen** duren minuten en maakt hij af, ook na een onderbreking:
  - een dutje doen;
  - op verkenning gaan;
  - een nieuw venster bekijken;
  - uitkijken vanaf een hoog venster;
  - een **trap bouwen** van twee vensters en die beklimmen;
  - **zijn kamer inrichten** met een kussen, lampje en plantje;
  - thuis een hobby doen;
  - **ruimte maken** door een venster opzij te schuiven of te verkleinen;
  - spelen.
- **Hij vindt er iets van.** Schud je zijn venster, dan valt hij eraf en is hij boos. Sluit je zijn trap of ruim je zijn kamer op, dan wordt hij verdrietig of knorrig.
- **Weer:** open je het Windows-widgetpaneel, dan leest hij het weer mee en dat kleurt zijn dag.
- **Jouw werk blijft van jou.** Het venster waarin je de laatste 2 minuten werkte, verplaatst of verkleint hij nooit. Gemaximaliseerde vensters ook niet.

Gaat er iets mis met je vensters, sleep ze dan gewoon terug; hij vindt dat even jammer en gaat verder.

## Doorgeven aan iemand zonder Python

Dubbelklik op **Bouw Wuzzy.cmd** (of `py -3 build.py`). Dat maakt één bestand: `dist\Wuzzy.exe` (ongeveer 175 MB). Stuur alleen dat bestand door; de ontvanger dubbelklikt erop, Python is niet nodig. Starten duurt een paar seconden, omdat het bestand zichzelf eerst uitpakt.

Windows kan de eerste keer waarschuwen omdat de app niet ondertekend is: *Meer info* → *Toch uitvoeren*.

## Testen

Voer vanuit deze map `py -3 -m unittest discover -s tests -t .` uit. De tests controleren de animatiebibliotheek, de instellingen, het gedrag van Wuzzy op een nagebootst bureaublad en de app zelf (onzichtbaar). Ze duren ongeveer een minuut. Een snelle controle is `py -3 wuzzy.py --smoke`.
