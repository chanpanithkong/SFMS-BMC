#!/bin/sh
# Camera service (SRS section 3.10). It may reach cameras on the local network, never the Internet (NFR-SEC-07).
set -eu
gateway=$(ip route | awk '/^default/ {print $3; exit}')
ip route del default
for net in 10.0.0.0/8 172.16.0.0/16 192.168.0.0/16; do
    ip route add "$net" via "$gateway" 2>/dev/null || true # a Docker network of its own may use the same range
done
# Without root from here on, so the routes cannot be changed back
exec su -s /bin/sh nobody -c 'exec setpriv --nnp go2rtc -config /cameras/go2rtc.yaml'
