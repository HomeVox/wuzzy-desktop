<p align="center">
  <img src="media/banner.png" alt="Wuzzy, een bureaubladmaatje voor Windows" width="100%">
</p>

<p align="center">
  <a href="https://github.com/HomeVox/wuzzy-desktop/releases/latest/download/Wuzzy.exe"><img src="https://img.shields.io/badge/Download-Wuzzy.exe-e87854?style=for-the-badge&logo=windows&logoColor=white" alt="Download Wuzzy.exe"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-11-5b78be?style=flat-square" alt="Windows 11">
  <img src="https://img.shields.io/badge/installeren-niet%20nodig-27a046?style=flat-square" alt="Installeren niet nodig">
  <img src="https://img.shields.io/github/v/release/HomeVox/wuzzy-desktop?style=flat-square&label=versie&color=8a6e5a" alt="Versie">
</p>

---

**Wuzzy** is een klein pluizig mannetje dat bij je op het bureaublad woont. Hij is geen programma dat je bedient: hij leeft zijn eigen leven. Hij heeft stemmingen die uren kunnen duren, maakt zijn eigen plannen en gedraagt zich alsof het zijn scherm is.

<table align="center">
  <tr>
    <td align="center"><img src="media/zwaaien.gif" width="160"><br><sub>zwaaien</sub></td>
    <td align="center"><img src="media/verlegen.gif" width="160"><br><sub>verlegen</sub></td>
    <td align="center"><img src="media/dansen.gif" width="160"><br><sub>dansen op je muziek</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="media/slapen.gif" width="160"><br><sub>een dutje doen</sub></td>
    <td align="center"><img src="media/boos.gif" width="160"><br><sub>boos als je hem eraf schudt</sub></td>
    <td align="center"><img src="media/lezen.gif" width="160"><br><sub>lekker lezen</sub></td>
  </tr>
</table>

## Wat doet hij?

| | |
|---|---|
| 🪟 **Vensters zijn zijn speeltuin** | Hij loopt over je vensters, klimt erop, schuift ze opzij en bouwt er soms een trap van. Het venster waarin jij typt laat hij met rust. |
| 🛋️ **Een eigen kamer** | Hij richt een hoekje in met een kussen, een lampje en een plantje. Haal je dat weg, dan vindt hij daar iets van. |
| 💭 **Stemmingen die blijven** | Blij, nieuwsgierig, verveeld, knorrig of slaperig: zijn humeur hangt af van wat er gebeurt en kan uren duren. |
| 🎵 **Muziek** | Zet je muziek aan, dan danst of drumt hij mee. |
| 🔔 **Meldingen en herinneringen** | Komt er een melding binnen, dan komt hij langs met een bordje en gaat daarna weer verder met zijn plan. |
| 🌦️ **Het weer** | Open je de Windows-widgets met het weer, dan merkt hij dat op: regen of zon beïnvloedt zijn humeur. |
| 😠 **Hij heeft gevoel** | Schud je het venster waar hij op staat, dan valt hij eraf en wordt hij boos. |

## Starten

1. Download **[Wuzzy.exe](https://github.com/HomeVox/wuzzy-desktop/releases/latest/download/Wuzzy.exe)**.
2. Dubbelklik erop. Installeren is niet nodig.
3. Waarschuwt Windows? Klik op **Meer info** en daarna op **Toch uitvoeren**. Dat komt doordat de app niet digitaal ondertekend is.

**Afsluiten:** klik op het Wuzzy-icoontje bij de klok (soms onder het pijltje **^**) en kies *Wuzzy afsluiten*.

> [!TIP]
> Klik kort op Wuzzy voor een reactie. Houd de muisknop ingedrukt om hem op te pakken en ergens anders neer te zetten.

## Privacy

Wuzzy kijkt alleen waar je vensters staan, zodat hij weet waar hij kan lopen. Wat er in je vensters staat, leest hij niet. Meldingen leest hij alleen op je eigen pc; er wordt niets opgeslagen of verstuurd.

## Zelf bouwen

<details>
<summary>Voor wie de code wil draaien</summary>

```powershell
py -3 -m pip install -r requirements.txt
py -3 wuzzy.py
```

Een eigen `Wuzzy.exe` maken:

```powershell
py -3 -m pip install pyinstaller
py -3 build.py
```

Testen: `py -3 -m unittest discover -s tests -t .`
</details>

## Licentie

De **code** valt onder de [MIT-licentie](LICENSE). Het figuurtje **Wuzzy**, zijn naam, uiterlijk en alle tekeningen en animaties in `assets/` zijn © HomeVox, alle rechten voorbehouden.
