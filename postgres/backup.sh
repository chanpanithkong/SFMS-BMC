#!/bin/sh
# Nightly compressed backup at 02:00, 14 daily and 8 weekly copies (NFR-OPS-03).
# Old copies are removed only after a newer backup has succeeded.
set -u
cd /backups && mkdir -p daily weekly

status() {
  printf '{"finished_at":"%s","size_bytes":%s,"result":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" > status.tmp
  mv status.tmp status.json
}

backup() {
  file="daily/shf-$(date +%Y%m%d-%H%M).dump"
  if pg_dump -Fc -f part.tmp && pg_restore -l part.tmp > /dev/null && mv part.tmp "$file"; then
    if [ "$(date +%u)" = 7 ]; then cp "$file" weekly/; fi
    ls -1r daily/*.dump | tail -n +15 | xargs -r rm -f
    ls -1r weekly/*.dump 2>/dev/null | tail -n +9 | xargs -r rm -f
    status "$(stat -c %s "$file")" ok
  else
    rm -f part.tmp
    status null failed
  fi
}

if [ "${1:-}" = now ]; then backup; cat status.json; exit; fi
[ -f status.json ] || backup
while true; do
  now=$(date +%s)
  next=$(date -d "$(date +%Y-%m-%d) 02:00:00" +%s)
  [ "$next" -gt "$now" ] || next=$((next + 86400))
  sleep $((next - now))
  backup
done
