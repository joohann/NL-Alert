# NL-Alert TV

An Android TV app that shows an NL-Alert full screen on your TV, in the
NL-Alert house style, with a live OpenStreetMap of your area and an optional
alarm sound.

It is a viewer for the [NL-Alert Home Assistant integration](../README.md).
Home Assistant is the trigger: the integration wakes the TV and starts this app
the moment an alert fires; the app then asks the integration for the current
alert and puts it on screen.

## How it works

1. When an alert matters for your location, the integration turns the Android TV
   on and launches this app over ADB (`am start`).
2. On launch the app asks the integration which alert to show
   (`/api/nl_alert/tv_alert`, with the login it got when it was paired) and
   shows it full screen. It closes itself when the alert is over.

**Test** in the TVs tab of the panel takes the same route with an example alert:
marked TEST and gone after 30 seconds. **Test stil** does the same without the
alarm. The panel reports it when
the TV did not fetch the alert. This needs integration 0.35.0 and app 0.3.0.

Nothing from the payload is ever executed; it is only shown.

## Build

You need Android Studio (Koala / 2024.1 or newer) or a JDK 17 and the Android
SDK. From this folder:

```bash
./gradlew assembleDebug
```

The APK lands in `app/build/outputs/apk/debug/app-debug.apk`. Create a
`local.properties` with `sdk.dir=/path/to/Android/sdk` if Android Studio has not
already (it does this on first open).

## Install on the TV

Enable developer options and ADB debugging on the TV, then:

```bash
adb connect <tv-ip>:5555
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

The app shows up in the Android TV home row with its own banner.

## Set it up

Pairing is done by scanning a QR code, so nothing is typed on the remote:

1. Open the app and choose **Connect**.
2. The app finds Home Assistant on your network automatically over mDNS
   (`_home-assistant._tcp`) and shows a QR code. If nothing is found, enter the
   address by hand.
3. Scan the code with your phone. It opens Home Assistant's own login, where you
   sign in (passkey/TOTP) and approve.
4. Home Assistant redirects back to a small server that runs on the TV only
   during pairing, which completes an OAuth exchange and stores a refresh token.
   The TV never holds a hand-typed token, and the access token is refreshed
   automatically.

Under **Settings** you can see which server is paired, **Pair again**, toggle the
**Sound**, and toggle the **Map**.

Use **Preview alert** on the main screen to see exactly how an alert looks
without waiting for one.

### How pairing works

The OAuth client id and redirect both point at `http://<tv-ip>:<port>/` on the
TV itself, so Home Assistant accepts them without an external IndieAuth fetch,
and the authorization code reaches the TV over the LAN. Because the refresh
token is tied to that client id, give the TV a fixed DHCP lease; if its IP
changes, just **Pair again**.

## Home Assistant automation

Your TV is already in Home Assistant through the ADB `androidtv` integration
(`media_player.android_tv_<ip>`). Add an automation that wakes it and starts the
app on a new alert:

```yaml
alias: NL-Alert naar TV
mode: restart
trigger:
  - platform: event
    event_type: nl_alert_new_alert
action:
  - service: media_player.turn_on
    target:
      entity_id: media_player.android_tv_192_168_0_134
  - delay: "00:00:03"
  - service: media_player.volume_set
    target:
      entity_id: media_player.android_tv_192_168_0_134
    data:
      volume_level: 0.6
  - service: androidtv.adb_command
    target:
      entity_id: media_player.android_tv_192_168_0_134
    data:
      command: "am start -a android.intent.action.MAIN -n nl.nlalert.tv/.ui.MainActivity"
```

The app reads the alert itself, so the automation only needs to turn the TV on
and launch it. If your TV ignores `media_player.turn_on`, that step is a
hardware (HDMI-CEC) limitation, not something the app can force; the launch
still works once the screen is on.

## House style

The screen uses the same applied NL-Alert look as the integration panel: the
dark Liquid Glass ground with the yellow ambient wash, translucent glass cards,
the horizontal NL-Alert logo lockup (yellow flag, white wordmark), and the
yellow/black palette. The launcher icon uses the mark only (the flag), without
the wordmark. The alarm tone is a synthesised alert tone, so no external audio
is bundled.

## Rename

The visible name lives in the `app_name` string (`res/values/strings.xml` and
`values-nl`), and the package id in `app/build.gradle.kts` (`applicationId`).
A rename is a one-line change in each.
