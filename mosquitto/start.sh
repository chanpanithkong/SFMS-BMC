#!/bin/sh
# Create the plugin's file on the first start, with the backend as its only manager.
set -eu
FILE=/mosquitto/data/dynamic-security.json
if [ ! -f "$FILE" ]; then
  mosquitto_ctrl dynsec init "$FILE" "$MQTT_USERNAME" "$MQTT_PASSWORD" >/dev/null
fi
chown -R mosquitto:mosquitto /mosquitto/data
chmod 600 "$FILE"
exec mosquitto -c /mosquitto/config/mosquitto.conf
