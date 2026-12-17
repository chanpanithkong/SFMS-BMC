# Node firmware: build, write, log in and test

These steps are the same for every ESP32 node. Wiring and commissioning are different for each type:

| Node | Firmware | Guide |
| --- | --- | --- |
| Hydroponic | `firmware/hydro-node/` | [HYDRO_NODE.md](HYDRO_NODE.md) |
| House | `firmware/house-node/` | [HOUSE_NODE.md](HOUSE_NODE.md) |
| Poultry | `firmware/poultry-node/` | [POULTRY_NODE.md](POULTRY_NODE.md) |

The messages between node and server are in [MQTT_CONTRACT.md](MQTT_CONTRACT.md).

## 1. Build and write

Docker is enough; ESP-IDF does not have to be installed. Run this in the project folder, with `hydro`, `house` or `poultry` at the end:

```powershell
docker run --rm -v "${PWD}/firmware:/project" -w /project espressif/idf:v5.5.1 bash build.sh poultry
```

Connect the board by USB and find its port in Device Manager (here `COM3`).

```powershell
pip install esptool
```

```powershell
cd firmware/poultry-node/build; python -m esptool --chip esp32 --port COM3 write_flash "@flash_args"
```

This keeps the settings of a node that is already in use. Do not use `erase_flash` on such a node.

Choices such as relay boards that switch ON at 0 V (`SFMS_OUTPUT_ACTIVE_LOW`) and the pin of the status LED are in the menu **SFMS node** of `idf.py menuconfig`. To keep a choice, write it in `firmware/sdkconfig.defaults` (all nodes) and delete the `build` folder of the node before the next build.

## 2. Log in the node

1. The Pi must give the time to the local network (NFR-REL-06), for example with `chrony` and `allow 192.168.1.0/24`. **Without the time a node keeps its safety rules, but it ignores commands**, because it cannot see whether a command is old. The coop lights also wait for the time.
2. In the app, open **Devices**, register the node and copy its password. It is shown once.
3. Open the serial console. Leave it with `Ctrl+]`.

```powershell
python -m serial.tools.miniterm COM3 115200
```

| Command | Use |
| --- | --- |
| `wifi "<name>" "<password>"` | Store the Wi-Fi login (2.4 GHz, WPA2) |
| `server <address of the Pi> <device ID> <password>` | Store the server login. A fifth value sets another time server. |
| `restart` | Apply both |
| `show` | Connection, clock and full state. Passwords are never shown. |
| `factory_reset ERASE` | Delete logins, settings, calibration, counters and unsent records |

The logins are stored unencrypted in the flash of the ESP32. Keep the box locked, and make a new password on the Devices page if a board is lost.

## 3. Status LED

GPIO 2, the blue LED on most boards:

| LED | Meaning |
| --- | --- |
| Blinks fast, 5 times a second | The clock is not set |
| Blinks slowly, every 2 seconds | No connection to the server |
| Steady | Clock and server are there |

## 4. Prove the watchdog on a bare board

Do this once for each node, with no load connected (NFR-REL-12). The emulator cannot show it, because it has no output pins.

1. Build the test version with `bash build.sh --bench poultry` and write `firmware/poultry-node/build-bench` to the board in the same way.
2. Fit the 10 kΩ resistors, switch an output ON and measure its pin.
3. Type `stall`. The output must go to 0 V within 10 s and stay there during the restart.
4. Write the normal firmware and use `factory_reset ERASE`.

The test version takes its inputs from the console. **Never use it with real loads.**

## 5. Tests for developers

```text
firmware/
  components/node_core/       commands, records, reports and storage rules of every node, without hardware code
  components/node_platform/   main loop, pins, flash, Wi-Fi and MQTT, serial console
  <type>-node/components/     the decisions of one type of node, without hardware code
  <type>-node/main/           its sensors and outputs
  host/                       tests
```

| Test | Command, in the `espressif/idf:v5.5.1` container with the whole project mounted |
| --- | --- |
| Rules of all nodes, the same tests as for the simulator, plus pins, storage, signals and messages | `pip install pytest`, then `make -C firmware/host test` (or `coverage`) |
| Whole firmware in the ESP32 emulator against a running development server | `bash firmware/build.sh --bench`, then `python firmware/host/qemu_hydro.py` or `python firmware/host/qemu_farm.py` |

The emulator has no Wi-Fi, sensors or output pins. Its tests take about 15 minutes each. Keep the computer awake: standby freezes the emulator, and the node then restarts with the reason `watchdog`.
