#!/bin/sh
# Time service of the Pi for the ESP32 nodes (NFR-REL-06). Run on the Pi itself, not in a container.
# Usage: sudo sh scripts/setup-time.sh [--rtc] <home network, for example 192.168.1.0/24>
#   --rtc   the Pi has a battery-backed clock: give the time to the nodes also before the Internet is back
set -eu
rtc=""
if [ "${1:-}" = --rtc ]; then rtc=1; shift; fi
net="${1:-}"
case "$net" in
  */*[!0-9]*|*[!0-9./]*|"") echo "Usage: sudo sh scripts/setup-time.sh [--rtc] 192.168.1.0/24" >&2; exit 2 ;;
  10.*/*|192.168.*/*|172.1[6-9].*/*|172.2[0-9].*/*|172.3[01].*/*) ;;
  *) echo "$net is not a home network with its size, such as 192.168.1.0/24" >&2; exit 2 ;;
esac
[ "$(id -u)" = 0 ] || { echo "Run this with sudo." >&2; exit 1; }

# chrony takes the place of systemd-timesyncd, which cannot serve time
command -v chronyd >/dev/null || { apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q chrony; }
grep -q '^confdir /etc/chrony/conf.d' /etc/chrony/chrony.conf || { echo "/etc/chrony/chrony.conf does not read /etc/chrony/conf.d" >&2; exit 1; }
{
  echo "# Written by scripts/setup-time.sh"
  echo "allow $net"
  echo "rtcsync"  # also tells the kernel that the clock is right, which the schedules wait for
  if [ -n "$rtc" ]; then echo "local stratum 10"; fi
} > /etc/chrony/conf.d/shf.conf
chronyd -p >/dev/null  # stops here when the settings are not valid
systemctl enable chrony
systemctl restart chrony

echo "Waiting for the Internet time, up to a minute ..."
if chronyc waitsync 6 1 0 10 >/dev/null; then
  echo "The clock is synchronised and the Pi gives the time to $net."
else
  echo "No Internet time yet. See: chronyc sources"
  if [ -n "$rtc" ]; then echo "Until it arrives, nodes get the time of the battery-backed clock."; else echo "Nodes get no time until it arrives."; fi
fi
if [ -n "$rtc" ]; then echo "Set CLOCK_TRUSTED=true in .env, then run: docker compose up -d"; fi
