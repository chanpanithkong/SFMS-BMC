#!/bin/sh
# Daily encrypted copy of the backups to a second device (NFR-OPS-05), at 03:00 after the 02:00 backup.
# The rclone remote `shf-offsite` must be of type crypt, so only encrypted files leave the Pi. Set it up with
# scripts/setup-offsite.sh. Copies older than 30 days are removed from the second device.
set -u
CONF=/config/rclone/rclone.conf
cd /backups

status() {
  printf '{"finished_at":"%s","result":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" > offsite.tmp
  mv offsite.tmp offsite.json
}

copy() {
  if ! rclone --config "$CONF" config show shf-offsite 2>/dev/null | grep -q '^type = crypt'; then
    echo "The remote shf-offsite is missing or not encrypted: run scripts/setup-offsite.sh" >&2
    status not_configured
    return
  fi
  if rclone --config "$CONF" copy /backups shf-offsite: --include '/daily/*.dump' --include '/weekly/*.dump' --include '/status.json' \
       --retries 5 --low-level-retries 10 --stats-log-level NOTICE &&
     rclone --config "$CONF" delete shf-offsite: --min-age 30d --include '/daily/*.dump'; then
    status ok
  else
    status failed
  fi
}

if [ "${1:-}" = now ]; then copy; cat offsite.json; exit; fi
[ -f offsite.json ] || copy
while true; do
  now=$(date +%s)
  next=$(date -d "$(date +%Y-%m-%d) 03:00:00" +%s 2>/dev/null || date -d "03:00" +%s)
  [ "$next" -gt "$now" ] || next=$((next + 86400))
  sleep $((next - now))
  copy
done
