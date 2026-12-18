#!/bin/sh
# Create the plugin's file on the first start, with the backend as its only manager.
set -eu
FILE=/mosquitto/data/dynamic-security.json
if [ ! -f "$FILE" ]; then
  mosquitto_ctrl dynsec init "$FILE" "$MQTT_USERNAME" "$MQTT_PASSWORD" >/dev/null
fi

CONF=/tmp/mosquitto.conf
cp /mosquitto/config/mosquitto.conf "$CONF"
printf '\nlistener 1883\n' >> "$CONF"
# TLS for the nodes with the certificate of the web app (NFR-SEC-03). Nodes check it against nginx/certs/ca.crt.
if [ -f /certs/server.crt ] && [ -f /certs/server.key ]; then
  mkdir -p /mosquitto/tls
  cp /certs/server.crt /certs/server.key /mosquitto/tls/
  chown -R mosquitto:mosquitto /mosquitto/tls
  chmod 600 /mosquitto/tls/server.key
  printf 'listener 8883\ncertfile /mosquitto/tls/server.crt\nkeyfile /mosquitto/tls/server.key\ntls_version tlsv1.2\n' >> "$CONF"
fi

chown -R mosquitto:mosquitto /mosquitto/data
chmod 600 "$FILE"
exec mosquitto -c "$CONF"
