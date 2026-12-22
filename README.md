# Smart Home and Farm (SHF)

Control and monitoring for a home, a poultry coop, NFT hydroponic lettuce and garden irrigation. It runs on one Raspberry Pi and works without Internet, in English and Khmer.

**Phases 1 to 5 are built:** hydroponics, house, poultry, soil irrigation, cameras, schedules, alerts, users and administration, with simulated nodes for trying it out. The ESP32 firmware of the four node types is built too and tested on a PC; the first three also in an emulator. None has run on real hardware yet. The cameras are tested with a simulated camera only. Air conditioners wait until their models are known.

| Document | Content |
| --- | --- |
| [docs/SRS.md](docs/SRS.md) | Requirements, version 1.9 |
| [docs/TRACEABILITY.md](docs/TRACEABILITY.md) | State, code and test of each requirement |
| [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md) | Phases and open work |
| [docs/MQTT_CONTRACT.md](docs/MQTT_CONTRACT.md) | Messages between nodes and server, for the firmware |
| [docs/NODE_FIRMWARE.md](docs/NODE_FIRMWARE.md) | ESP32 nodes: build, write, log in, test the firmware, and install new versions over the network |
| [docs/SYSTEM_DIAGRAM.md](docs/SYSTEM_DIAGRAM.md) | System architecture and per-zone device connection diagrams (including Telegram & Facebook webhooks) |
| [docs/HARDWARE_CHECKLIST.md](docs/HARDWARE_CHECKLIST.md) | Complete device checklist, supplier links, and estimated USD budget for all 4 areas |
| [docs/HYDRO_NODE.md](docs/HYDRO_NODE.md), [HOUSE_NODE.md](docs/HOUSE_NODE.md), [POULTRY_NODE.md](docs/POULTRY_NODE.md), [IRRIGATION_NODE.md](docs/IRRIGATION_NODE.md) | Wiring and commissioning of each type of node |

## Start

You need Docker with Compose v2. On Windows, run the `sh` command in Git Bash.

```bash
sh scripts/setup.sh 192.168.1.10     # the address of the Pi; leave it out for this computer only
docker compose up -d --build
```

1. Open `https://localhost`, or `https://` and the address of the Pi. The simpler viewer website, for a wall screen or tablet, is at the same address with `:8443`.
2. Sign in with `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`, and choose a new password.
3. Install `nginx/certs/ca.crt` as a trusted certificate on each phone and computer. Never share `ca.key`.

If another program uses port 80 or 443, change `HTTP_PORT` or `HTTPS_PORT` in `.env`. With another HTTPS port, also add the address with its port to `ALLOWED_ORIGINS`.

## Try it without hardware

```bash
export SHF_ADMIN_USERNAME=admin SHF_ADMIN_PASSWORD='your new password'
python -m simulator setup --zones 4 --houses 1 --coops 1 --gardens 1   # makes demo zones and nodes
docker compose --profile simulator up -d --force-recreate simulator

python -m simulator fault hydro-1 tank_low           # make a fault
python -m simulator fault hydro-1 tank_low --clear   # end it
python -m simulator fault coop-1 hot                 # heat the coop; the fan starts after some minutes
```

`python -m simulator fault --help` lists all faults.

## Cameras

Cameras with RTSP and H.264 video on your own network. Pages show a photo, live video after a press, and photos with alerts, which are kept for 30 days. Nothing is recorded.

```bash
sh scripts/setup.sh                      # an older installation: adds CAMERA_KEY to .env
docker compose --profile cameras up -d   # starts the camera service with the rest
```

Then add the cameras in the app under **Administration, Cameras**. Use the same command after each update, so that the camera service is updated too. Keep `CAMERA_KEY` with your other secrets: without it, the saved camera passwords cannot be read and must be entered again.

To try it without a camera:

```bash
CAMERA_SIMULATOR=camera-simulator:8554 docker compose --profile cameras --profile camera-simulator up -d
```

Address `rtsp://camera-simulator:8554/main`, small video `rtsp://camera-simulator:8554/small`, user `camera`, password `test-camera`.

If a camera "cannot be reached" although other programs on this computer see it, look at the networks of Docker: `docker network inspect $(docker network ls -q) --format '{{.Name}} {{json .IPAM.Config}}'`. When one of them contains the address of the camera, Docker sends the traffic there. This happens on computers with many Docker projects, not on a Pi that runs only SHF.

## Telegram & Facebook Messenger

### Telegram

1. Create a bot with @BotFather and put its token and name in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_NAME` in `.env`.
2. For a group, add its chat ID to `TELEGRAM_GROUP_CHAT_IDS`.
3. By default the worker uses long polling (`getUpdates`), which needs no public URL. To use **webhook mode** instead, set `TELEGRAM_WEBHOOK_URL` (for example `https://your-domain/api/webhooks/telegram`) and a random `TELEGRAM_WEBHOOK_SECRET` in `.env`. The worker registers the webhook automatically on start, and the backend verifies `X-Telegram-Bot-Api-Secret-Token` on `POST /api/webhooks/telegram`.
4. Run `docker compose up -d`.
5. Each person links their account in **My profile**. There they can also set quiet hours: only critical alerts arrive during them, the others in one message afterwards.

### Facebook Messenger

1. Create a Meta App with the Messenger product linked to your Facebook Page, and set `FACEBOOK_PAGE_ACCESS_TOKEN`, `FACEBOOK_APP_SECRET`, `FACEBOOK_VERIFY_TOKEN`, and (optionally) `FACEBOOK_PAGE_ID` and `FACEBOOK_RECIPIENT_IDS` in `.env`.
2. Configure the Messenger webhook in Meta Developers to point to `https://your-domain/api/webhooks/facebook` using your `FACEBOOK_VERIFY_TOKEN`, and subscribe to `messages` and `messaging_postbacks` (and `messaging_referrals` for `m.me` links).
3. Run `docker compose up -d`.
4. Each person links their Messenger account in **My profile** (via the `m.me` link or by sending the one-time code to the Page). Quiet hours apply to Facebook Messenger alerts as well.

Admins can turn on two-factor sign-in in **My profile**. If an admin loses the phone, another admin sets a new password for them, which also turns it off.

## Development

```bash
# tests
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt        # Windows: .venv\Scripts\pip
.venv/bin/pytest --cov=app

# web app with live reload on http://localhost:3000
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile simulator up -d
cd frontend-web
npm ci
npm run dev
```

Pages: `npm run check` and `npm test` in `frontend-web`. Load test with 30 simulated nodes, also for the Raspberry Pi before real use: see the first lines of `simulator/load.py`.

`npm run build` first checks that every text has a Khmer translation. To add a text, write it in English inside `tr("…")` and add its Khmer to `src/messages/km.json`.

After a change to the database models, run `alembic revision --autogenerate` in `backend/`, then check the new file by hand.

## Operation

| Task | Command |
| --- | --- |
| State of all services | `docker compose ps`, or **System health** in the app |
| Logs | `docker compose logs -f backend worker` |
| Update | `git pull && docker compose up -d --build` |
| Back up now | `docker compose exec backup sh /backup.sh now` |

A backup also runs every night at 02:00. If the computer was off or asleep then, the backup runs a few minutes after it is on again.

### Restore a backup

This replaces all current data.

```bash
docker compose exec backup sh -c 'ls /backups/daily /backups/weekly'
docker compose stop backend worker
docker compose exec postgres psql -U shf_owner -d postgres -c 'drop database shf' -c 'create database shf'
docker compose exec backup sh -c 'pg_restore -d shf /backups/daily/FILE.dump'
docker compose up -d
```

### On the Raspberry Pi

- Use a 64-bit system and a USB SSD, and set the time zone to `Asia/Phnom_Penh`.
- Set up the time service, with your own network. The ESP32 nodes ignore commands until they have the time.

  ```bash
  sudo sh scripts/setup-time.sh 192.168.1.0/24          # add --rtc before the network when the Pi has a battery-backed clock
  ```

- Schedules wait until the clock of the Pi is synchronised. Set `CLOCK_TRUSTED=true` in `.env` only when the Pi has a battery-backed clock (RTC).
- For access from outside, install Tailscale on the Pi. Do not open ports on the router.
- Monitoring (optional): `sh scripts/setup-monitoring.sh` after Tailscale is set up. Uptime Kuma (port 3001) and Dozzle (port 8080) then listen only on the Tailscale address and need a sign-in. The script prints the checks to add in Uptime Kuma.
- Off-site copy (optional): `sh scripts/setup-offsite.sh` sends an encrypted copy of the backups to a second computer, NAS or cloud store every night at 03:00. Keep the encryption password outside the Pi.
- Off-site monitor (optional): put a check address, for example from healthchecks.io with a 1-minute period and a 5-minute grace time, in `HEARTBEAT_URL` in `.env`. That service tells you when the Pi stops calling it, also after a power cut.
- MQTT over TLS (optional): see section 1 of `docs/NODE_FIRMWARE.md`.

## Safety

Maintenance mode in the app does not cut the power. Switch off the manual isolator before you touch pumps or wiring.
