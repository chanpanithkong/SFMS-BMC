#!/bin/bash
# Builds the firmware of the given nodes (hydro, house, poultry, irrigation), or of all. Runs in the espressif/idf:v5.5.1 container.
#   build.sh [node ...]            normal firmware, in <node>-node/build
#   build.sh --bench [node ...]    test build for the emulator, in <node>-node/build-bench, with the image flash.bin
# VERSION=1.9.0 in front gives another version, in its own folder <node>-node/build...-1.9.0
# TLS=1 in front connects to the broker on port 8883 and checks its certificate with ../nginx/certs/ca.crt (NFR-SEC-03),
#   in its own folder <node>-node/build...-tls. Run scripts/setup.sh with the Pi's address first.
set -e
cd "$(dirname "$0")"
build=build defaults="../sdkconfig.defaults" key=signing_key.pem
if [ "$1" = --bench ]; then
    shift
    build=build-bench defaults="../sdkconfig.defaults;../sdkconfig.bench" key=bench_key.pem
fi
if [ ! -f $key ]; then
    python -m espsecure generate_signing_key --version 1 $key
    [ $key = bench_key.pem ] || echo "Created firmware/$key. Keep a copy in a safe place, and never put it on the Pi or in Git."
fi
options=()
if [ "$TLS" = 1 ]; then
    [ -f ../nginx/certs/ca.crt ] || { echo "nginx/certs/ca.crt is missing: run scripts/setup.sh first." >&2; exit 1; }
    cp ../nginx/certs/ca.crt ca.crt
    build=$build-tls defaults="$defaults;../sdkconfig.tls"
fi
if [ -n "$VERSION" ]; then
    build=$build-$VERSION
    options=("-DPROJECT_VER=$VERSION")
fi
[ $# -gt 0 ] || set -- hydro house poultry irrigation
for node in "$@"; do
    (
        cd "$node-node"
        # ESP-IDF keeps old settings in the build folder, so a change of the defaults needs a new file
        for file in ../sdkconfig.defaults ../sdkconfig.bench ../sdkconfig.tls; do
            [ ! $file -nt $build/sdkconfig ] || rm -f $build/sdkconfig
        done
        idf.py -B $build "${options[@]}" -DSDKCONFIG=$build/sdkconfig -DSDKCONFIG_DEFAULTS="$defaults" build
        python -m espsecure verify_signature --version 1 --keyfile ../$key $build/sfms-$node-node.bin | grep -q "Signature is valid" ||
            { echo "sfms-$node-node.bin is NOT signed with $key" >&2; exit 1; }
        [[ $build != build-bench* ]] || (cd $build && python -m esptool --chip esp32 merge_bin --fill-flash-size 4MB -o flash.bin @flash_args)
    )
done
