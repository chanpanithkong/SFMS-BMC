#!/bin/sh
# Prepare the monitoring tools (NFR-SEC-06, NFR-OPS-08): Uptime Kuma and Dozzle, reachable only on the Tailscale address.
# Usage on the Pi, after Tailscale is set up: sh scripts/setup-monitoring.sh [dozzle user name]
set -eu
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Run scripts/setup.sh first."; exit 1; }

ip=$(tailscale ip -4 2>/dev/null | head -n 1 || true)
[ -n "$ip" ] || { echo "Tailscale has no address. Set it up first: https://tailscale.com/download/linux"; exit 1; }
if grep -q '^TAILSCALE_IP=' .env; then
  sed -i "s/^TAILSCALE_IP=.*/TAILSCALE_IP=$ip/" .env
else
  printf '\nTAILSCALE_IP=%s\n' "$ip" >> .env
fi

port() { sed -n "s/^$1=//p" .env | tail -1 | tr -d '\r'; }
KUMA_PORT=$(port KUMA_PORT); DOZZLE_PORT=$(port DOZZLE_PORT)
user=${1:-admin}
password=$(openssl rand -hex 10)
umask 077
docker run --rm amir20/dozzle:v11.6.3 generate "$user" --password "$password" --name "$user" > monitoring/dozzle/users.yml
chmod 644 monitoring/dozzle/users.yml  # Dozzle reads it as another user; it holds only a password hash

docker compose --profile monitoring up -d uptime-kuma dozzle
cat <<MSG
Dozzle (container logs): http://$ip:${DOZZLE_PORT:-8080}  user $user  password $password
Uptime Kuma:             http://$ip:${KUMA_PORT:-3001}  open it now and create its account, before anyone else on the tailnet does.

In Uptime Kuma, add these monitors with a 60 s interval and 1 retry, so a stopped service shows within 2 minutes:
  HTTP   nginx      https://nginx/api/health        (ignore TLS errors)
  HTTP   backend    http://backend:8000/api/health
  TCP    mosquitto  mosquitto port 1883
  HTTP   worker     http://backend:8000/api/health/worker
  HTTP   mqtt link  http://backend:8000/api/health/mqtt
MSG
