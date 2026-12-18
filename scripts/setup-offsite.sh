#!/bin/sh
# Set up the daily encrypted copy of the backups to a second device (NFR-OPS-05).
# Usage on the Pi: sh scripts/setup-offsite.sh
# rclone asks for the place first (an SFTP login on a second computer or NAS, a USB disk shared over SMB,
# or a cloud store), then for the encryption password. Keep that password outside the Pi: without it the copies cannot be read.
set -eu
cd "$(dirname "$0")/.."
cat <<MSG
1. Create a remote named "store" for the place where the copies go.
2. Create a remote named "shf-offsite" of type "crypt", with remote "store:shf-backups",
   "standard" file name encryption and a new password. Write the password down outside the Pi.
MSG
docker compose run --rm --entrypoint rclone offsite --config /config/rclone/rclone.conf config
docker compose --profile offsite up -d offsite
docker compose exec offsite sh /offsite.sh now
