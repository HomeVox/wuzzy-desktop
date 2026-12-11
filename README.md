<p align="center">
  <img src="media/banner.png" alt="Wuzzy, een bureaubladmaatje voor Windows" width="100%">
</p>

<p align="center">
  <a href="https://github.com/HomeVox/wuzzy-desktop/releases/download/v1.0-beta/Wuzzy.exe"><img src="https://img.shields.io/badge/Download-Wuzzy.exe%20(beta)-e87854?style=for-the-badge&logo=windows&logoColor=white" alt="Download Wuzzy.exe"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-11-5b78be?style=flat-square" alt="Windows 11">
  <img src="https://img.shields.io/badge/installeren-niet%20nodig-27a046?style=flat-square" alt="Installeren niet nodig">
  <img src="https://img.shields.io/badge/versie-1.0%20beta-e8a33d?style=flat-square" alt="Versie 1.0 beta">
</p>

---

**Wuzzy** is een klein pluizig mannetje dat bij je op het bureaublad woont. Hij is geen programma dat je bedient: hij leeft zijn eigen leven. Hij heeft stemmingen die uren kunnen duren, maakt zijn eigen plannen en gedraagt zich alsof het zijn scherm is.

Hij heeft **289 animaties**: van zwaaien, dansen en slapen tot boos stampen, klimmen en lezen.

> [!NOTE]
> Wuzzy is nog in **beta**. Gaat er iets raar of hapert hij? Laat het weten via [Issues](https://github.com/HomeVox/wuzzy-desktop/issues).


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

1. Download **[Wuzzy.exe](https://github.com/HomeVox/wuzzy-desktop/releases/download/v1.0-beta/Wuzzy.exe)**.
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

De **code** valt onder de [MIT-licentie](LICENSE). Het figuurtje **Wuzzy**, zijn naam, uiterlijk en alle tekeningen en animaties zijn © HomeVox, alle rechten voorbehouden.
