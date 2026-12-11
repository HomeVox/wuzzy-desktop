# Verbeterplan Wuzzy Desktop

Opgesteld 10-12-2026 na een volledige doorloop van alle code (`wuzzy.py`, `pet.py`, `world.py`, `animation.py`, `windows.py`, `screen.py`, `media.py`, `props.py`, `choices.py`, `pose_transition.py`, `sounds.py`, de PowerShell-scripts), `animations.json` (277 clips) en `assets\` (277 webp, 115 MB).

## Wat is gecontroleerd en in orde

- De rooktest `python wuzzy.py --smoke` slaagt.
- `pyflakes` vindt geen fouten of ongebruikte imports.
- `activity.log` is leeg, dus er zijn geen fouten en geen trage UI-updates gelogd.
- Alle 277 clips hebben een bestand en er zijn geen weesbestanden. De verplichte velden zijn er en geen id komt dubbel voor.
- Alle groepen die de code kiest (`idle`, `click`, `fall`, `walk`, …) bestaan en zijn gevuld.
- Alle actienamen in de code bestaan in de catalogus, of worden bewust opgevangen (`curious` → `pose_surprised`, de geknipte `desk_*`-clips).
- Ollama draait alleen lokaal: proxy uit, redirects geblokkeerd, cloudmodellen geweigerd. Schermopnames gaan niet naar buiten.
- Een overgangsmorph kost 11 ms om op te zetten en 1,5 ms per frame. Een clip decoderen kost gemiddeld ~120 ms, op de achtergrondthread.

---

## Fase 1: Echte bugs (eerst doen)

### 1.1 Verweesde PowerShell-processen ✅ opgelost 10-12-2026
*Job Object in `windows.bind_child`, oudercontrole en pijpcontrole in `read_media.ps1`, 6 wezen opgeruimd. Getest: harde stop laat 0 processen achter.*
**Bevinding:** er draaien nu **6 `read_media.ps1`-processen waarvan het Wuzzy-proces al weg is**. De oudste is van 07:07 vanochtend. Het script draait in een oneindige `while ($true)`. Als het schrijven naar de pijp mislukt, vangt `catch` dat af en gaat de lus gewoon door. Dat gebeurt telkens wanneer Wuzzy crasht, via Taakbeheer wordt gestopt of opnieuw wordt opgestart zonder `quit()`. Bij elke herstart komt er dus een proces bij.
**Aanpak:**
1. Python (`media.py`): stop het kindproces in een Windows **Job Object** met `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. Dan sterft het altijd mee, ook bij een harde crash.
2. PowerShell (`read_media.ps1`): stop de lus als `[Console]::Out` faalt of het ouderproces niet meer bestaat. Geef daarvoor de PID mee en controleer elke ronde `Get-Process -Id`.
3. Ruim de bestaande wezen eenmalig op.
**Klaar als:** na een geforceerde stop (`taskkill /f`) van pythonw zijn binnen 5 s geen `read_media`-processen meer over.

### 1.2 Wuzzy kan twee keer starten ✅ opgelost 10-12-2026
*Named mutex in `windows.claim_single_instance`; een tweede start haalt het bestaande bedieningsvenster naar voren. Getest, ook herstart na een harde stop.*

Er is geen controle op een al draaiende instantie. Twee keer dubbelklikken geeft twee pluisbollen, twee mediascripts en twee schrijvers op `settings.json`.
**Aanpak:** gebruik een named mutex (`CreateMutexW("Local\\WuzzyDesktop")`) in `main()`. Draait Wuzzy al, breng dan het bestaande bedieningsvenster naar voren (`FindWindow` + `SetForegroundWindow`) en stop.

### 1.3 "Bekijk nu" doet soms stil niets ✅ opgelost 10-12-2026
`wuzzy.py:458`: als er al een automatische schermcontrole loopt, geeft `watch.request()` `False` terug. `sample_now` stopt dan zonder melding.
**Aanpak:** toon in dat geval "Hij kijkt al, even geduld…", of zet het verzoek in de wachtrij en voer het uit zodra de lopende controle klaar is.

### 1.4 Een beschadigd instellingenbestand laat Wuzzy crashen bij het starten ✅ opgelost 10-12-2026
`load_settings` controleert alleen of het bestand een dict is. Bij `"reminders": [{"label": "x"}]` (zonder `when`), `"long_after": "abc"` of `"pace": 5` crasht Wuzzy bij het starten of later in `tick`.
**Aanpak:** maak een `validate_settings()` die elk veld op type en bereik controleert, ongeldige herinneringen weggooit en voor de rest standaardwaarden invult.

### 1.5 Foutafhandeling in de tick en bij afsluiten ✅ opgelost 10-12-2026
- `wuzzy.py:485`: na een fout roept `tick` `pet.enter("idle")` aan. Als dat zelf faalt, stopt de animatielus voorgoed, want de `finally` plant wel een nieuwe tick, maar de fout ontsnapt eerst. **Aanpak:** zet een eigen `try` om het herstel en zet bij een tweede fout de toestand hard terug (mode `idle`, `IDLE_ACTION`, geen overgang).
- `quit()` (`wuzzy.py:548`): faalt `settings()` of `pet.close()`, dan wordt `root.destroy()` niet bereikt en blijft er een onzichtbaar proces hangen. **Aanpak:** zet elke opruimstap in een eigen `try`, met `destroy()` in een `finally`.
- In een ctypes-callback (`windows.py:298`, `WM_NCHITTEST`) kan `getpixel` buiten het beeld vallen. Dat geeft een foutmelding op stderr en een verkeerde klikrespons. **Aanpak:** begrens de coördinaten of vang `IndexError` af en geef `-1` terug.

### 1.6 Kleinere fouten ✅ opgelost 10-12-2026
- De instelling "Pluisbol tonen" wordt niet opgeslagen (`visible` ontbreekt in `settings()`). Na een herstart is hij altijd weer zichtbaar.
- In het crashlog staat nog `project-t-error.txt` (`wuzzy.py:592`). Maak daar `%LOCALAPPDATA%\Wuzzy Desktop\crash.txt` van, naast het activiteitenlog.
- `pet.py:561`: `hasattr(self,"duration")` is altijd waar. Dat is dode code.

---

## Fase 2: Schaal en meerdere schermen

### 2.1 Vaste pixelwaarden schalen niet mee ✅ opgelost 10-12-2026
*`Pet.u()`/`Pet.body()` voor lichaamsafstanden, ook in `world.py` en de schaduw; vensterverschuiving en hangpunt bewust vast. 100% gedraagt zich als voorheen (getest).*

Op de meeste plekken gebruikt de code `px()` en `display_scale`, maar op deze plekken staan nog ruwe pixels: `pet.py:409` (`±75`), `pet.py:819-820` (`55`, `14`), `pet.py:893` (`110`) en `pet.py:857` (`52`). Op 75% grootte (jouw huidige instelling) blijft Wuzzy daardoor verder van de schermrand dan nodig, en de terugloop na de boze stomp eindigt op een andere plek dan bij 100%.
**Aanpak:** zet alle afstanden om naar `px(...) * display_scale`, via één hulpfunctie `self.u(v)`.

### 2.2 DPI per monitor
De app is Per-Monitor-V2-bewust, maar de spritegrootte (`SCALE`) is vast. Op een 150%-scherm naast een 100%-scherm lijkt Wuzzy op het ene scherm 1,5× kleiner dan op het andere.
**Aanpak:** lees `GetDpiForMonitor` voor het scherm waar hij staat en vermenigvuldig dat met `display_scale`. Dit pas doen na stap 3.1, omdat het schalen dan goedkoper is.

---

## Fase 3: Prestaties en geheugen

### 3.1 Assets vooraf voorbereiden ✅ deels opgelost 10-12-2026
*Gemeten: frames bijsnijden scheelt 3,8× geheugen (hele bibliotheek 5,6 GB → 1,5 GB), alle 15.797 frames pixel-identiek. Cachebudget 84 → 48 MB (9 i.p.v. 5 clips, evenveel herladen). Vooraf voorbereide bestanden bewust niet gedaan: decoderen 185 → 53 ms, maar de map zou van 115 naar ~415 MB groeien (lossless), en het decoderen gebeurt al op de achtergrond.*

Nu krijgt elk frame bij het laden een LANCZOS-resize en wordt het op een canvas van 288×320 geplakt (`animation.py:place`). Alleen 5 van de 277 clips zijn `prepared`. Een gemiddelde clip neemt in het geheugen ~22 MB in. Met een cache van 84 MB passen er dus maar 3 à 4 clips in, en `pose_neutral` alleen al gebruikt er 27.
**Aanpak:**
1. Maak een eenmalig script `bereid_assets.py` dat elke clip al geplaatst en geschaald opslaat (`prepared: true`). Dat bespaart ~120 ms decodeertijd per clip en geeft minder wachtmomenten bij `animation_waiting`.
2. Sla per frame alleen de bijgesneden bbox plus een offset op, in plaats van het volle canvas van 288×320. Verwachte geheugenwinst: 3 à 5×. Daarna past de hele idle-reeks in de cache.
3. Haal dubbele, identieke frames weg en gebruik in plaats daarvan `duration` (gebeurt deels al).
**Klaar als:** het geheugengebruik van pythonw na 10 minuten gebruik onder ~120 MB blijft en er geen zichtbare haperingen meer zijn bij een clipwissel.

### 3.2 Tickfrequentie
*Gemeten 10-12-2026: ~16 s CPU per minuut (~27% van één kern). Hoge prioriteit.*
In rust tikt de app op 36 Hz en tijdens `doze` op 60 Hz (`doze` staat in `MOTION_MODES`). **Aanpak:** tik bij een stilstaand frame (`asleep`, een idle-pose op het laatste frame) op ~10 Hz, en meet het CPU-gebruik vóór en na. Dat is nog niet gemeten, want het proces was gesloten tijdens de controle.

---

## Fase 4: Inhoud van de animatiebibliotheek

### 4.1 Beschrijvingen van de bron-clips
Alle **109 `bron_*`-clips** hebben dezelfde plaatshouder als beschrijving: "Een complete variant uit Wuzzy's nieuwe sprites." Op het tabblad Animaties ziet dat er onaf uit.
**Aanpak:** schrijf per clip een korte contextzin die past bij het label.

### 4.2 98 clips worden nooit vanzelf gespeeld
**98 clips** zitten in geen enkele groep en worden ook niet direct door de code aangeroepen (de overgangen, de sleepclips en de geknipte clips niet meegeteld). Voorbeelden zijn de wekker, de megafoon, het vlaggetje, de tuinierclips, de werk- en maakclips en alle `bron_d0e0e3a2_*`-sprongen. Ze zijn alleen handmatig te kiezen.
**Aanpak:** wijs ze toe aan passende groepen (`attention`, `play`, `morning`, `desk`, `click`). De groep `desk` heeft nu maar 1 clip (`desk_work`), dus de werkblokreactie is altijd dezelfde.

### 4.3 Verkeerde categorie
`bron_b602f52d_1` "Achter zijn laptop typen" staat onder **Overgangen** en hoort bij **Werken en maken**. Loop alle bron-clips met labels zoals "bijkomen" of "veren" ook na.

### 4.4 Overgangen en sleepclips in de keuzelijst
De categorieën **Overgangen** en **Oppakken en slepen** zijn als losse animatie weinig zinvol en zien er afgekapt uit. **Aanpak:** verberg ze in de keuzelijst, of zet ze onder "Geavanceerd".

### 4.5 Props: dode code
`props.py` tekent ook een bloempotje en een steen/papiertje, en `world.py:191` verwijst naar `sweep_floor` voor `flower`. `PROP_ACTIONS` staat echter alleen `folder` toe. **Keuze:** maak het bloempotje beschikbaar met een knop "Zet een plantje neer" (de clips `tend_plant` en `sweep_floor` bestaan al), of haal de dode code weg.

---

## Fase 5: Bedieningsvenster (UX) ✅ grotendeels opgelost 10-12-2026
*Nieuw venster (`ui.py`): zijbalk met vijf pagina's, actietegels, zoekbare animatiebibliotheek, schakelaars en segmentknoppen, rusttijden direct bewaard, snelle herinneringen met verwijderknop per regel, donker rechtermuisklikmenu met submenu's, donkere titelbalk, overal "Wuzzy". Nog open: herinneringen bewerken/herhalen, tray-icoon.*

1. **Consistente naam.** In de UI staat nog "Pluisbol" ("Pluisbol tonen", "Laat Ollama Pluisbolreacties kiezen"). Maak daar overal "Wuzzy" van.
2. **Rusttijden slaan direct op**, net als alle andere instellingen. Nu is daarvoor een losse knop "Opslaan" nodig, die ook naast een tekst over de huidige context staat.
3. **Indeling van Instellingen → Gedrag.** De rijvolgorde springt nu door elkaar (0, 4, 5, 6, 7, 1, 2, 3, 8, 9). Groepeer in blokken: *Uiterlijk* (tonen, grootte), *Beweging* (zelf bewegen, levendigheid, snelheid), *Rust* (inactiviteit, duur), *Geluid & muziek*.
4. **Herinneringen.** Toon de tijd met datum, maak bewerken mogelijk (dubbelklik), voeg herhaling toe (dagelijks) en sneltoetsen voor 5/15/30/60 minuten.
5. **Toestemming.** Geef de opties die de cursor of vensters bewegen (`cursor_nudge`, `window_auto`) een korte uitleg in de UI over wat ze precies doen.
6. **Tray-icoon** (optioneel): een icoon in het systeemvak in plaats van het geminimaliseerde venster, met hetzelfde menu als de rechtermuisklik.

---

## Fase 6: Onderhoudbaarheid

1. **Versiebeheer.** Er is geen git. Doe `git init` met een `.gitignore` (`__pycache__`) en een eerste commit, *vóór* de wijzigingen hierboven. Dan kan elke fase terug worden gedraaid.
2. ✅ **Tests** (10-12-2026: `tests\`, 30 tests; de plaatshoudertest staat als verwachte fout tot stap 4.1). Breid `--smoke` uit tot een kleine testset:
   - controle van de catalogus: bestanden, groepen, labels, dat elke naam in de code bestaat en dat contexten geen plaatshouders zijn;
   - toestandsautomaat: elke `mode` leidt binnen N seconden gesimuleerde tijd terug naar `idle` (bij een vaste `random.seed`);
   - `validate_settings` met kapotte invoer.
3. **`pet.py` opsplitsen.** Het bestand heeft 1160 regels en de klasse `Pet` doet alles: fysica, keuzes, rendering, schaduw en bordjes. Splits het in `render.py` (render, schaduw, bordje), `behavior.py` (`choose_spontaneous`, idle-reeks, media) en `motion.py` (lopen, vallen, randen). Doe dit pas als de tests er zijn.
4. **Gedeelde PowerShell-helper.** `screen.py` en `media.py` bevatten dezelfde code om een script te starten. Maak daar één `run_ps()` van.
5. **Opruimen.** Haal de oude Project T-titels uit `COMPANION_WINDOWS` zodra Project T niet meer naast Wuzzy draait. Werk `Lees mij.md` bij met de nieuwe functies.

---

## Voorgestelde volgorde

| # | Stap | Inspanning | Risico |
|---|------|-----------|--------|
| 1 | ✅ git init + eerste commit (6.1) | 5 min | geen |
| 2 | ✅ Verweesde PowerShell-processen (1.1) + opruimen | 30 min | laag |
| 3 | ✅ Eén instantie tegelijk (1.2) | 20 min | laag |
| 4 | ✅ Instellingen valideren, foutafhandeling, kleine bugs (1.3–1.6) | 45 min | laag |
| 5 | ✅ Tests uitbreiden (6.2) | 45 min | geen |
| 6 | ✅ Pixelwaarden schalen (2.1) | 20 min | laag |
| 7 | ✅ Bijsnijden in geheugen (3.1) | 1–2 u | middel: visueel nalopen |
| 8 | Bibliotheek: beschrijvingen, groepen, categorieën (4.1–4.4) | 1 u | laag |
| 9 | ✅ UX van het bedieningsvenster (5), deels | 1–2 u | laag |
| 10 | ✅ CPU (in beeld 25%→13%, weg 2,5%) · Tickfrequentie (3.2), DPI per monitor (2.2) | 1 u | middel |
| 11 | Props-keuze (4.5), `pet.py` opsplitsen (6.3) | 2 u | middel |

Fase 1 levert direct merkbare stabiliteit op. Fase 3 en 4 maken Wuzzy het meest zichtbaar beter.
