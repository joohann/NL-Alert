# NL-Alert voor Home Assistant

<p align="center">
  <img src="docs/banner-disclaimer.svg" width="820" alt="Onofficieel hulpmiddel. Vertrouw hier nooit alleen op. Geen band met de Rijksoverheid, het ministerie van Justitie en Veiligheid of NL-Alert. De gegevens van public-warning.app kunnen vertragen of uitvallen. NL-Alert op je telefoon en het luchtalarm blijven leidend.">
</p>

<p align="center">
  <a href="../../releases/latest"><img src="https://img.shields.io/github/v/release/joohann/NL-Alert?label=release" alt="Latest release"></a>
  <a href="../../actions/workflows/validate.yml"><img src="https://github.com/joohann/NL-Alert/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
  <a href="../../actions/workflows/hassfest.yml"><img src="https://github.com/joohann/NL-Alert/actions/workflows/hassfest.yml/badge.svg" alt="Hassfest"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2024.6%2B-blue" alt="Home Assistant 2024.6 or later">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#english"><img src="https://img.shields.io/badge/English%20below-ffe500?style=for-the-badge&logo=googletranslate&logoColor=111111" alt="Read in English"></a>
</p>

<p align="center">
  <img src="docs/demo.gif" width="820" alt="Het NL-Alert paneel in Home Assistant: landelijk overzicht, instellingen en de speaker-keuzelijst">
</p>

<p align="right">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=joohann&repository=NL-Alert&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open je Home Assistant en voeg deze repository toe aan de Marketplace."></a>
</p>

---

Custom integration die actieve NL-Alert waarschuwingen ophaalt en doorgeeft aan je huis: alarm door de speakers, een gesproken aankondiging, een kritieke notificatie op je telefoon, de Android TV-app op je televisie en het gewaarschuwde gebied op een kaart.

## Functionaliteit

**Alarmeert gericht**
- Gaat af bij een alert waarvan het gebied jouw locatie dekt, bij een landelijke melding en bij een test. Een incident twee provincies verderop wordt wel getoond en gelogd, maar blijft stil.
- Een instelbare straal in km laat een brand net buiten de grens ook meetellen; de afstand tot de rand van het gebied staat bij elke melding.

**Geluid en spraak**
- Zes eigen alarmtonen, waaronder een slow whoop. Geen verwijzingen naar bestanden van andere integraties.
- Tweetalig: een NL-Alert is Nederlands en meestal Engels na `***`. Beide worden uitgesproken, elk in de eigen taal; ontbreekt het Engels, dan kan het via HA's eigen `ai_task` vertaald worden.
- Koppel een `siren`- of `switch`-entiteit die tegelijk met het alarmgeluid afgaat, ook zonder speakers. Standaard loopt de sirene even lang als het geluid, gelezen uit het bestand zelf.
- Nachtmodus: zachter volume binnen een tijdvenster, eventueel met een ander geluid.

**Notificaties en TV**
- Kritieke notificaties: iOS critical alert en Android alarm-stream. Voor toestellen die de alarm-stream negeren (veel Samsungs) is er per toestel een gesproken variant.
- Android TV-app: installeert en koppelt zich via ADB vanuit de tab TV's, en opent bij een melding vanzelf schermvullend op de tv. Met **Testen** krijg je een voorbeeldmelding, met of zonder geluid.
- Oudere tv's: koppel per tv een HDMI-CEC-module; de integratie zet de tv dan zelf aan, ook als ADB of de app hapert.

**Paneel met kaart**
- Landelijk overzicht, geschiedenis met locatie, slepen, zoomen en dubbelklikken. De kaartlaag is instelbaar: OpenStreetMap, Esri, of je eigen tegel-URL.
- Maandelijkse luchtalarmtest op de eerste maandag om 12:00:00, overgeslagen op feestdagen.
- Eigen brand-icoon via de lokale `brand/` map, geen PR naar de home-assistant/brands-repo nodig.

## Het paneel

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/panel-overview-dark.png">
    <img src="docs/panel-overview-light.png" width="860" alt="Landelijk overzicht met de kaart en de actieve alerts ernaast">
  </picture>
</p>

Alles wat nu speelt in één blik: de kaart van Nederland met het gewaarschuwde gebied, en de actieve alerts ernaast met de afstand tot jouw locatie. Onderaan staat de geschiedenis van eerdere meldingen, met een klik om naar de locatie te zoomen.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/panel-settings-dark.png">
    <img src="docs/panel-settings-light.png" width="430" alt="Het instellingenscherm met links de rail en rechts de sectie Alarm">
  </picture>
  &nbsp;
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/panel-notify-dark.png">
    <img src="docs/panel-notify-light.png" width="430" alt="De speaker-keuzelijst, open met zoeken en een teller">
  </picture>
</p>

Elke instelling zit in één scherm, verdeeld over een rail: speakers, alarmgeluid, stem, notificaties, nachtmodus, TV en de tests. De keuzelijsten zijn doorzoekbaar en opslaan gaat vanzelf. Klopt er iets niet, dan zegt het paneel precies wát — een verdwenen media player, een ontbrekend geluidsbestand, een TTS-engine die niet gekozen is.

## TV's

Een melding hoort ook op de tv. Twee manieren, naast elkaar te gebruiken, beide in te stellen in de tab **TV's** van het paneel:

- **Android TV**: Home Assistant installeert de NL-Alert-app via ADB en opent hem schermvullend bij een melding. Daarna keert de tv terug naar wat je keek. Geen app-winkel nodig.
- **Oudere tv zonder app**: koppel een HDMI-CEC-module. Bij een melding zet NL-Alert de tv via die module aan, en als je wilt op een vaste HDMI-poort. De module geeft zelf geen beeld, dus de melding verschijnt niet op deze tv. Dit loopt buiten de app om, dus het werkt ook als ADB of de app hapert. Een Android TV mag die CEC-schakelaar ook krijgen, zodat de tv eerst fysiek aangaat en de app daarna in beeld komt.

<p align="center">
  <img src="docs/tv-app-alert.png" width="430" alt="De NL-Alert-app op een Android TV toont een melding schermvullend, met de tekst links en het getroffen gebied op een kaart rechts">
  &nbsp;
  <img src="docs/tv-app-idle.png" width="430" alt="De NL-Alert-app in ruststand: het logo en 'Geen actieve meldingen'">
</p>

Kies **Tv toevoegen**; het paneel leidt je er stap voor stap doorheen. Eenmalig op een Android TV: zet onder **Ontwikkelaarsopties** zowel `USB-foutopsporing` als `Netwerk-foutopsporing` aan, zet `Netwerkstandby` aan zodat de tv uit stand-by te wekken is, en accepteer eenmalig *"Debuggen via dit apparaat toestaan?"* op het scherm.

### Hardware voor oudere tv's

- **HDMI-CEC-module (ESP)**: [voorbeeld op AliExpress](https://nl.aliexpress.com/item/1005009725684108.html). De module stuurt CEC-commando's naar de tv. De tv moet HDMI-CEC ondersteunen en het moet aanstaan in het tv-menu, bijvoorbeeld als Anynet+, Simplink, EasyLink of Bravia Sync.
- **Firmware**: [esphome-hdmi-cec-remote](https://github.com/joohann/esphome-hdmi-cec-remote), met de uitleg om hem te installeren. In Home Assistant krijg je een `switch`-entiteit, die je in de tab TV's als CEC-schakelaar aan de tv koppelt. Op de apparaatpagina van de module kies je of de tv alleen aangaat of naar HDMI 1 t/m 4 schakelt. De module heeft daarnaast een afstandsbediening als webpagina.

## Installatie

**Marketplace** (Home Assistant 2026.11 en nieuwer, waar HACS onderdeel van de core werd)

De **Add to Marketplace**-knop hierboven voegt de repository in één stap toe; installeer daarna **NL-Alert** en herstart Home Assistant. Of met de hand:

1. Open de **Marketplace** en klik rechtsboven op **Add from link**.
2. Plak `https://github.com/joohann/NL-Alert`, categorie **Integration**.
3. Installeer **NL-Alert** en herstart Home Assistant.

Op oudere versies met HACS los geïnstalleerd lopen dezelfde stappen via HACS, drie stipjes, **Custom repositories**.

**Handmatig**

Kopieer de map `custom_components/nl_alert` naar je `config/custom_components/` en herstart Home Assistant.

Daarna in beide gevallen: ga naar **Instellingen → Apparaten & diensten → Integratie toevoegen** en zoek naar "NL-Alert".

## Instellen

Bij het toevoegen vraagt de integratie alleen om je locatie en het ophaalinterval. Al het andere staat in het **NL-Alert paneel** in de zijbalk.

De **maandelijkse luchtalarmtest** vereist de **Holiday**-integratie van Home Assistant (land: Nederland). Zonder feestdagenkalender wordt de test elke maand overgeslagen in plaats van geraden — een sirene op Koningsdag is erger dan een gemiste test. Home Assistant meldt dit zelf via Reparaties.

## Entiteiten

| Entiteit | Beschrijving |
| --- | --- |
| `binary_sensor.nl_alert_alert_in_gebied` | Aan zodra een alert jouw gebied dekt |
| `sensor.nl_alert_actieve_alerts_nl` | Aantal actieve alerts in Nederland |
| `sensor.nl_alert_actieve_alerts_in_gebied` | Aantal in jouw gebied |
| `sensor.nl_alert_laatste_actieve_alert_nl` | Tekst van de laatste landelijke alert |
| `sensor.nl_alert_laatste_alert_in_gebied` | Tekst van de laatste alert bij jou |
| `button.nl_alert_test_*` | Vier testknoppen |

Er is ook een service `nl_alert.test_alert` en een Lovelace-kaart `custom:nl-alert-card`.

## Beperkingen / aandachtspunten

- **Het paneel is alleen Nederlands.** De config flow is NL en EN; de paneelteksten nog niet.
- **De TV-app vereist ADB over netwerk.** De tv moet `Netwerk-foutopsporing` aan hebben staan en deze Home Assistant eenmalig toestaan. Een oudere tv zonder app koppel je in plaats daarvan via een HDMI-CEC-module.
- **Kritieke notificaties zijn een verzoek, geen garantie.** Op iOS alleen met Apple's critical-alert-recht; op Android hangt het van het toestel af.
- **Kaartlagen veranderen.** CARTO zet sinds augustus 2026 "API KEY REQUIRED" in elke tegel. Standaard is nu OpenStreetMap; Esri staat als alternatief klaar en je kunt elke andere tegel-URL invullen.
- **Exacte timing.** De maandelijkse test vuurt op de seconde, maar tussen het commando en geluid uit een cloud-gekoppelde speaker zit latentie.

## Ontwikkelen

De pure logica — URL-opbouw, berichtsplitsing, geometrie, tijdvensters, notificatie-payloads en de kalenderberekening — heeft offline checks die geen draaiende Home Assistant nodig hebben:

```bash
python3 custom_components/nl_alert/tests/offline_checks.py
```

## Licentie

MIT — zie [LICENSE](LICENSE).

---

# English

<p align="center">
  <img src="docs/banner-disclaimer-en.svg" width="820" alt="Unofficial tool. Never rely on this alone. Not affiliated with or endorsed by the Dutch government or NL-Alert. Data from public-warning.app can be delayed or go offline. NL-Alert on your phone and the sirens remain authoritative.">
</p>

<p align="center">
  <a href="#nl-alert-voor-home-assistant"><img src="https://img.shields.io/badge/Nederlands%20boven-ffe500?style=for-the-badge&logo=googletranslate&logoColor=111111" alt="Lees in het Nederlands"></a>
</p>

A Home Assistant custom integration that fetches active NL-Alert warnings and passes them to your home: an alarm over the speakers, a spoken announcement, a critical notification on your phone, the Android TV app on your television, and the warned area on a map. NL-Alert is the Dutch national public warning system.

## Features

**Alarms on what concerns you**
- Fires for an alert whose area covers your location, for a national message, and for a test. An incident two provinces away is shown and logged, but stays silent.
- An adjustable radius in km lets a fire just outside the boundary count too; the distance to the edge of the area is shown with every message.

**Sound and speech**
- Six built-in alarm tones, including a slow whoop. No references to files from other integrations.
- Bilingual: an NL-Alert is Dutch, and usually English after `***`. Both are spoken, each in its own language; if the English is missing it can be translated through HA's own `ai_task`.
- Attach a `siren` or `switch` entity that sounds alongside the alarm tone, even with no speakers. By default the siren runs exactly as long as the sound, read from the file itself.
- Night mode: a softer volume within a time window, optionally with a different sound.

**Notifications and TV**
- Critical notifications: iOS critical alert and the Android alarm stream. For devices that ignore the alarm stream (many Samsungs) there is a per-device spoken variant.
- Android TV app: installs and pairs itself over ADB from the TVs tab, and opens full-screen on the TV when an alert fires. **Testen** (test) shows an example alert, with or without sound.
- Older TVs: attach an HDMI-CEC module per TV; the integration then powers the set on itself, even when ADB or the app fails.

**Panel with a map**
- National overview, history with location, drag, zoom and double-click. The map layer is configurable: OpenStreetMap, Esri, or your own tile URL.
- Monthly siren test on the first Monday at 12:00:00, skipped on public holidays.
- Its own brand icon through the local `brand/` folder, no PR to home-assistant/brands needed.

## The panel

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/panel-overview-dark.png">
    <img src="docs/panel-overview-light.png" width="860" alt="National overview with the map and the active alerts beside it">
  </picture>
</p>

Everything going on right now at a glance: the map of the Netherlands with the warned area, and the active alerts beside it with the distance to your location. Below sits the history of earlier messages, each with a click to zoom to its location.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/panel-settings-dark.png">
    <img src="docs/panel-settings-light.png" width="430" alt="The settings screen with the rail on the left and the Alarm section on the right">
  </picture>
  &nbsp;
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/panel-notify-dark.png">
    <img src="docs/panel-notify-light.png" width="430" alt="The speaker picker, open with search and a count">
  </picture>
</p>

Every setting lives in one screen, split over a rail: speakers, alarm sound, voice, notifications, night mode, TV and the tests. The pickers are searchable and saving happens on its own. If something is wrong, the panel says exactly what — a media player that is gone, a missing sound file, a TTS engine that was not picked.

## TVs

An alert belongs on the TV too. Two ways, usable side by side, both set up in the **TVs** tab of the panel:

- **Android TV**: Home Assistant installs the NL-Alert app over ADB and opens it full-screen when an alert fires. Afterwards the TV returns to what you were watching. No app store needed.
- **Older TV without an app**: attach an HDMI-CEC module. On an alert NL-Alert powers the TV on through that module and, if you want, switches it to a fixed HDMI port. The module has no picture of its own, so the alert does not appear on this TV. This runs outside the app, so it keeps working even when ADB or the app fails. An Android TV may carry that CEC switch too, so the set physically powers on first and the app then appears.

<p align="center">
  <img src="docs/tv-app-alert.png" width="430" alt="The NL-Alert app on an Android TV showing an alert full-screen, with the text on the left and the affected area on a map on the right">
  &nbsp;
  <img src="docs/tv-app-idle.png" width="430" alt="The NL-Alert app at rest: the logo and 'No active alerts'">
</p>

Choose **Tv toevoegen** (add TV); the panel, which is in Dutch, takes you through it step by step. One-off on an Android TV: under **Developer options** turn on both `USB debugging` and `Network debugging`, turn on `Network standby` so the set can be woken from standby, and accept *"Allow debugging from this device?"* on screen once.

### Hardware for older TVs

- **HDMI-CEC module (ESP)**: [example on AliExpress](https://nl.aliexpress.com/item/1005009725684108.html). The module sends CEC commands to the TV. The TV must support HDMI-CEC and have it enabled in its menu, for example as Anynet+, Simplink, EasyLink or Bravia Sync.
- **Firmware**: [esphome-hdmi-cec-remote](https://github.com/joohann/esphome-hdmi-cec-remote), with instructions to install it. Home Assistant gets a `switch` entity that you attach as the CEC switch to the TV in the TVs tab. On the module's device page you choose whether the TV only turns on or switches to HDMI 1 to 4. The module has a remote control as a web page too.

## Installation

**Marketplace** (Home Assistant 2026.11 and later, where HACS became part of core)

The **Add to Marketplace** button above adds the repository in one step; then install **NL-Alert** and restart Home Assistant. Or by hand:

1. Open the **Marketplace** and click **Add from link** in the top right.
2. Paste `https://github.com/joohann/NL-Alert`, category **Integration**.
3. Install **NL-Alert**, then restart Home Assistant.

On older versions with HACS installed separately, the same steps live under HACS, three dots, **Custom repositories**.

**Manual**

Copy the `custom_components/nl_alert` folder into your `config/custom_components/` directory and restart Home Assistant.

Then in both cases: go to **Settings → Devices & services → Add integration** and search for "NL-Alert".

## Setup

When you add it, the integration only asks for your location and the check interval. Everything else lives in the **NL-Alert panel** in the sidebar.

The **monthly siren test** needs Home Assistant's **Holiday** integration (country: Netherlands). Without a holiday calendar the test is skipped each month rather than guessed — a siren on a national holiday is worse than a missed test. Home Assistant flags this itself under Repairs.

## Entities

| Entity | What it holds |
| --- | --- |
| `binary_sensor.nl_alert_alert_in_gebied` | On as soon as an alert covers your area |
| `sensor.nl_alert_actieve_alerts_nl` | Number of active alerts in the Netherlands |
| `sensor.nl_alert_actieve_alerts_in_gebied` | Number in your area |
| `sensor.nl_alert_laatste_actieve_alert_nl` | Text of the latest national alert |
| `sensor.nl_alert_laatste_alert_in_gebied` | Text of the latest alert near you |
| `button.nl_alert_test_*` | Four test buttons |

There is also a `nl_alert.test_alert` service and a Lovelace card `custom:nl-alert-card`.

## Notes

- **The panel is Dutch only.** The config flow is NL and EN; the panel text is not yet.
- **The TV app needs ADB over the network.** The TV must have `Network debugging` on and allow this Home Assistant once. An older TV without an app is attached through an HDMI-CEC module instead.
- **Critical notifications are a request, not a guarantee.** On iOS only with Apple's critical-alert entitlement; on Android it depends on the device.
- **Map layers change.** Since August 2026 CARTO stamps "API KEY REQUIRED" on every tile. The default is now OpenStreetMap; Esri is ready as an alternative and you can fill in any other tile URL.
- **Exact timing.** The monthly test fires on the second, but there is latency between the command and sound from a cloud-connected speaker.

## Development

The pure logic — URL building, message splitting, geometry, time windows, notification payloads and the calendar calculation — has offline checks that need no running Home Assistant:

```bash
python3 custom_components/nl_alert/tests/offline_checks.py
```

## License

MIT — see [LICENSE](LICENSE).
