# SHF Mobile (Flutter)

Android & iOS mobile app for **Smart Home and Farm (SHF)**, mirroring `frontend-web` with the same Deep Emerald/Gold Light & Dark theme, English/Khmer (`EN`/`KM`) UI, live WebSocket updates, and full Admin + Operator controls.

## Features
- **Main:** Dashboard, House (with 2-step high-power confirmation & All Off), Poultry, Hydroponics (circulation & manual dosing), Irrigation (Water now / Stop / Stop all), Cameras (authenticated snapshots), Schedules, Alerts (with alert photos & Acknowledge).
- **My Profile:** EN/KM language sync, **Telegram** & **Facebook Messenger** account linking, Quiet Hours, Change Password.
- **Administration** *(for `admin` users)*: Overview, Devices (with Maintenance toggle), Zones (create/delete), Cameras, Alert Rules (enable/disable & **Test** alert), Users, Audit Log, System Health.
- **LAN & Tailscale Ready:** Configurable Server URL on the Sign-In screen with an optional **Trust local LAN certificate** switch for the Raspberry Pi's self-signed HTTPS certificate (`nginx/certs/ca.crt`).

## Run & Build

```bash
cd mobile
flutter pub get
flutter run                # on connected Android/iOS device or emulator
flutter build apk --release
```
