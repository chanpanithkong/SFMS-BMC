#!/bin/sh
# Nightly compressed backup at 02:00, 14 daily and 8 weekly copies (NFR-OPS-03).
# A backup that was missed because the computer was off or asleep runs as soon as it is on again.
# A failed backup is tried again after an hour. Old copies are removed only after a newer backup has succeeded.
set -u
cd /backups && mkdir -p daily weekly

status() {
  printf '{"finished_at":"%s","size_bytes":%s,"result":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" > status.tmp
  mv status.tmp status.json
}

backup() {
  file="daily/shf-$(date +%Y%m%d-%H%M).dump"
  if pg_dump -Fc -f part.tmp && pg_restore -l part.tmp > /dev/null && mv part.tmp "$file"; then
    # Weekly copy: when the newest one is about seven days old
    if [ -z "$(find weekly -name '*.dump' -mmin -10000)" ]; then cp "$file" weekly/; fi
    ls -1r daily/*.dump | tail -n +15 | xargs -r rm -f
    ls -1r weekly/*.dump 2>/dev/null | tail -n +9 | xargs -r rm -f
    status "$(stat -c %s "$file")" ok
  else
    rm -f part.tmp
    status null failed
  fi
}

if [ "${1:-}" = now ]; then backup; cat status.json; exit; fi
# Look every five minutes instead of sleeping until 02:00: a long sleep stands still while the computer is asleep
while true; do
  now=$(date +%s)
  due=$(date -d "$(date +%Y-%m-%d) 02:00:00" +%s)
  [ "$due" -le "$now" ] || due=$((due - 86400))
  last=$(stat -c %Y status.json 2>/dev/null || echo 0)
  if [ "$last" -lt "$due" ]; then
    backup
  elif grep -q '"failed"' status.json && [ $((now - last)) -ge 3600 ]; then
    backup
  fi
  sleep 300
done
