# SHF Mobile (Flutter)

Android & iOS mobile app for **Smart Home and Farm (SHF)**, mirroring `frontend-web` with the same Deep Emerald/Gold Light & Dark theme, English/Khmer (`EN`/`KM`) UI, live WebSocket updates, and full Admin + Operator controls.

## Features
- **Four tabs:** Home (is everything fine?), My farm (House, Poultry, Hydroponics, Irrigation), Alerts with a number badge, and More.
- **Controls:** every hand control asks for a time and ends by itself. Strong appliances and doses ask for a confirmation first.
- **Cameras, schedules, profile:** photos that renew, schedules on and off, language, light/dark, quiet hours, **Telegram** and **Messenger** links, password.
- **Administration** *(for `admin` users)*: devices and maintenance mode, zones, cameras, alert rules, users, audit log, system health.
- **On the website only:** live video, new schedules, and adding or changing devices, cameras and users.
- **LAN & Tailscale Ready:** Configurable Server URL on the Sign-In screen with an optional **Trust local LAN certificate** switch for the Raspberry Pi's self-signed HTTPS certificate (`nginx/certs/ca.crt`).

## Run & Build

```bash
cd mobile
flutter pub get
flutter run                # on connected Android/iOS device or emulator
flutter build apk --release
```

## Code
- `lib/core/theme.dart`: colours, one per kind of place. `lib/widgets/ui_kit.dart`: cards, badges, sheets, and `LiveList`, which loads a page, keeps it fresh and shows errors.
- Fonts are in `assets/fonts` (Geist and Noto Sans Khmer, the same as the website).
- Khmer texts are in `lib/core/i18n.dart`. `flutter test` fails when a text has no Khmer, or when a screen does not fit on a 320 px phone.
