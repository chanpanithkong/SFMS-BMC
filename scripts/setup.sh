#!/bin/sh
# Prepare a new installation: random secrets in .env and a local certificate for HTTPS.
# Usage: sh scripts/setup.sh [extra host name or IP address ...]
set -eu
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  umask 077
  tr -d '\r' < .env.example | while IFS= read -r line; do
    case "$line" in
      ADMIN_PASSWORD=change-me) echo "ADMIN_PASSWORD=$(openssl rand -hex 10)" ;;
      *=change-me) echo "${line%%=*}=$(openssl rand -hex 32)" ;;
      ALLOWED_ORIGINS=*)
        list='"https://localhost","https://shf.local","https://localhost:8443","https://shf.local:8443"'
        for host in "$@"; do list="$list,\"https://$host\",\"https://$host:8443\""; done  # 8443: the viewer website
        echo "ALLOWED_ORIGINS=[$list]" ;;
      *) echo "$line" ;;
    esac
  done > .env  # without Windows line ends, which would hide the values to replace
  echo "Created .env. The first sign-in name and password are in ADMIN_USERNAME and ADMIN_PASSWORD."
else
  if grep -q '^CAMERA_KEY=' .env; then
    echo ".env exists and was not changed."
  else # an installation from before the cameras
    printf '\n# Encrypts the camera passwords in the database\nCAMERA_KEY=%s\n' "$(openssl rand -hex 32)" >> .env
    echo ".env exists. Added CAMERA_KEY; nothing else was changed."
  fi
fi

if [ ! -f nginx/certs/server.crt ]; then
  names="DNS:localhost,DNS:shf.local,IP:127.0.0.1"
  for host in "$@"; do
    case "$host" in *[!0-9.]*) names="$names,DNS:$host" ;; *) names="$names,IP:$host" ;; esac
  done
  cd nginx/certs
  # Own minimal settings: with the system's, some OpenSSL versions add basicConstraints twice, and OpenSSL 3
  # clients such as Mosquitto then refuse the certificate as invalid
  printf '[req]\ndistinguished_name=dn\nx509_extensions=ca\n[dn]\n[ca]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n' > ca.cnf
  openssl req -x509 -config ca.cnf -newkey rsa:2048 -nodes -days 3650 -subj "/CN=SHF local CA" -keyout ca.key -out ca.crt 2>/dev/null
  openssl req -newkey rsa:2048 -nodes -subj "/CN=shf.local" -keyout server.key -out server.csr 2>/dev/null
  printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\nauthorityKeyIdentifier=keyid\n' "$names" > server.ext
  openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 800 -extfile server.ext -out server.crt 2>/dev/null
  rm -f server.csr server.ext ca.srl ca.cnf
  echo "Created nginx/certs/server.crt. Install nginx/certs/ca.crt as a trusted certificate on each phone and computer."
else
  echo "The certificate exists and was not changed."
fi
