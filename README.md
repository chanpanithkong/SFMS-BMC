# Smart Home and Farm (SHF)

Control and monitoring for a home, a poultry coop and NFT hydroponic lettuce. It runs on one Raspberry Pi and works without Internet, in English and Khmer.

**Phase 1 is built:** hydroponics, alerts, users and administration, with simulated nodes for trying it out. The ESP32 firmware of the hydroponic node is built too, but not yet tested on real hardware. House, poultry and schedules come later.

| Document | Content |
| --- | --- |
| [docs/SRS.md](docs/SRS.md) | Requirements, version 1.6 |
| [docs/TRACEABILITY.md](docs/TRACEABILITY.md) | State, code and test of each requirement |
| [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md) | Phases and open work |
| [docs/MQTT_CONTRACT.md](docs/MQTT_CONTRACT.md) | Messages between nodes and server, for the firmware |
| [docs/HYDRO_NODE.md](docs/HYDRO_NODE.md) | Hydroponic node: wiring, firmware and commissioning |

## Start

You need Docker with Compose v2. On Windows, run the `sh` command in Git Bash.

```bash
sh scripts/setup.sh 192.168.1.10     # the address of the Pi; leave it out for this computer only
docker compose up -d --build
```

1. Open `https://localhost`, or `https://` and the address of the Pi.
2. Sign in with `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`, and choose a new password.
3. Install `nginx/certs/ca.crt` as a trusted certificate on each phone and computer. Never share `ca.key`.

If another program uses port 80 or 443, change `HTTP_PORT` or `HTTPS_PORT` in `.env`. With another HTTPS port, also add the address with its port to `ALLOWED_ORIGINS`.

## Try it without hardware

```bash
export SHF_ADMIN_USERNAME=admin SHF_ADMIN_PASSWORD='your new password'
python -m simulator setup --zones 4                  # makes 4 demo zones and nodes
docker compose --profile simulator up -d simulator

python -m simulator fault hydro-1 tank_low           # make a fault
python -m simulator fault hydro-1 tank_low --clear   # end it
```

`python -m simulator fault --help` lists all faults.

## Telegram

1. Create a bot with @BotFather and put its token and name in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_NAME` in `.env`.
2. For a group, add its chat ID to `TELEGRAM_GROUP_CHAT_IDS`.
3. Run `docker compose up -d`.
4. Each person links their account in **My profile**.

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

`npm run build` first checks that every text has a Khmer translation. To add a text, write it in English inside `tr("…")` and add its Khmer to `src/messages/km.json`.

After a change to the database models, run `alembic revision --autogenerate` in `backend/`, then check the new file by hand.

## Operation

| Task | Command |
| --- | --- |
| State of all services | `docker compose ps`, or **System health** in the app |
| Logs | `docker compose logs -f backend worker` |
| Update | `git pull && docker compose up -d --build` |
| Back up now | `docker compose exec backup sh /backup.sh now` |

A backup also runs every night at 02:00.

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
- Install `chrony` and let it serve time to the ESP32 nodes.
- For access from outside, install Tailscale on the Pi. Do not open ports on the router.

## Safety

Maintenance mode in the app does not cut the power. Switch off the manual isolator before you touch pumps or wiring.
