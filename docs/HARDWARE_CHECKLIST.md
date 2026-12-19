# SHF Hardware & Device Checklist

Procurement, wiring, and pre-commissioning checklist for the **Smart Home, Poultry Farm, Hydroponic Lettuce, and Soil Irrigation System** ([SRS.md](SRS.md) v1.7).

> **Safety (`C-08`, `IF-HW-02`–`04`):** All 230 V AC mains wiring, MCBs, 30 mA RCDs, contactors, and manual isolators must be installed and inspected by a qualified electrician.

---

## Quick Count Summary (Minimum Full 4-Area Setup)

| Item | Minimum Qty | Notes |
| --- | :---: | --- |
| Raspberry Pi 4 (4/8 GB) or Pi 5 | 1 | Central server (Docker Compose) |
| USB SSD (≥ 120 GB) | 1 | Persistent storage & nightly backups |
| ESP32-DevKitC (WROOM-32, 4 MB flash) | 5 | 2× Hydroponics (2+ reservoirs), 1× House, 1× Poultry, 1× Irrigation *(max 30 nodes)* |
| IP65+ Weatherproof Enclosures | 4+ | Outdoor / coop / hydroponic / garden nodes |

---

## 1. Central Server & Network

- [ ] **1 × Raspberry Pi 4 (4 GB / 8 GB) or Raspberry Pi 5** (64-bit OS)
- [ ] **1 × Active cooling** (heatsink + fan or official active cooler) + official power supply
- [ ] **1 × USB SSD (≥ 120 GB)** + USB 3.0 adapter/enclosure
- [ ] **1 × Battery-backed RTC module** *(recommended for Pi 4 so schedules work after power cuts without Internet — `NFR-REL-06`)*
- [ ] **1 × UPS** sized for Pi + Wi-Fi router + ONT *(required for remote access & Telegram alerts during outages — `A-05`)*
- [ ] **1 × 2.4 GHz Wi-Fi Router / Access Point** *(verify RSSI −70 dBm or better at every node location)*

---

## 2. Hydroponic Lettuce Node *(×1 set per reservoir — minimum 2 reservoirs, designed for 4+)*

Reference: [HYDRO_NODE.md](HYDRO_NODE.md)

### Controller & Enclosure
- [ ] **1 × ESP32-DevKitC (WROOM-32, 4 MB flash)** *(avoid WROVER on default pins GPIO 16/17)*
- [ ] **1 × IP65+ enclosure** with cable glands + physical separation of mains & low-voltage wiring
- [ ] **5 × 10 kΩ resistors** (pull-down to GND on GPIO 23, 16, 17, 18, 19 — `IF-HW-01`)
- [ ] **1 × 5 V / 12 V DC power supply** for controller and dosing pumps

### Circulation & 4-Hour Backup Power (`IF-HW-08`)
- [ ] **1 × Circulation pump** (12 V or 24 V DC recommended to run directly from battery without an inverter)
- [ ] **1 × Relay or MOSFET driver** rated for pump starting current (+ flyback diode for DC / RC snubber for AC)
- [ ] **1 × Manual isolator switch** reachable outside the box, **disconnecting both mains and backup supply**, clearly labelled (`IF-HW-03`)
- [ ] **1 × Backup battery + charger** sized for **4 hours** continuous circulation *(may be shared across reservoirs if sized for all pumps together, with one fuse per zone)*
- [ ] **1 × Battery fuse & over-discharge protection** (ventilated, dry location)
- [ ] **1 × Mains-present opto-isolator** (wired to GPIO 25)
- [ ] **1 × Battery voltage divider** (`100 kΩ` + `10 kΩ` + `100 nF`, fused lead connected directly to battery terminal, wired to GPIO 32)

### Sensors
- [ ] **1 × Tank float switch** — contact **closed when water is present** (GPIO 33, fail-safe on cut cable)
- [ ] **1 × Flow sensor** (Hall pulse type) or **flow switch** (GPIO 26, open-collector, max 3.3 V)
- [ ] **1 × DS18B20** waterproof solution temperature probe + **1 × 4.7 kΩ pull-up resistor** (GPIO 4)
- [ ] **1 × pH probe + amplifier board** (output ≤ 3.0 V) + **1 × 100 kΩ pull-down resistor** (GPIO 34)
- [ ] **1 × EC probe + isolated amplifier board** (output ≤ 3.0 V, **electrically isolated** from pH circuit — `IF-HW-06`) + **1 × 100 kΩ pull-down resistor** (GPIO 35)
- [ ] *(Optional)* **1 × A02YYUW** waterproof ultrasonic level sensor (serial TX to GPIO 27, 3.3 V logic)

### Automatic Dosing (`FR-HYDRO-16`–`21`, `IF-HW-07`)
- [ ] **4 × 12 V DC peristaltic dosing pumps** (non-siphoning when unpowered): pH Up, pH Down, Nutrient A, Nutrient B
- [ ] **4 × MOSFET driver modules + flyback diodes** (GPIO 16, 17, 18, 19)
- [ ] **4 × Labelled, closed chemical containers with spill trays** (kept separate, out of reach of children/animals)

### Optional Automatic Top-Up (`FR-HYDRO-11`)
- [ ] *(Optional)* **1 × 12 V DC Normally-Closed (NC) solenoid valve** + MOSFET/relay + separate fused 12 V supply + **10 kΩ pull-down** (GPIO 21)
- [ ] *(Optional)* **1 × High-level float switch** — contact **closed while water is below high level** (GPIO 22)

---

## 3. House Control Node *(×1 per house area, up to 14 outputs)*

Reference: [HOUSE_NODE.md](HOUSE_NODE.md)

- [ ] **1 × ESP32-DevKitC (WROOM-32, 4 MB flash)** + enclosure + 5 V power supply
- [ ] **10 kΩ pull-down resistors** on every configured output GPIO (`IF-HW-01`)
- [ ] **Opto-isolated relay modules** for lamps & fans (rated for load type; add **RC snubber / varistor** on fan motors — `IF-HW-05`)
- [ ] **Per high-power appliance** *(e.g., mechanical-switch rice cooker — `IF-HW-02`)*:
  - [ ] **1 × Contactor ≥ 20 A, AC-1** (relay module drives coil only)
  - [ ] **1 × Dedicated ≤ 16 A circuit with MCB + 30 mA RCD**
  - [ ] **1 × Manual isolator** reachable outside the controller box
- [ ] *(Optional)* **Local push-buttons** for lamps and fans *(never for high-power appliances; add `10 kΩ` pull-up to 3.3 V if using GPIO 34–39)*
- [ ] *(Deferred — `OI-07`)* **38 kHz IR blaster LED + transistor** for air conditioners *(once AC models are confirmed)*

---

## 4. Poultry Coop Node *(×1 per coop)*

Reference: [POULTRY_NODE.md](POULTRY_NODE.md)

- [ ] **1 × ESP32-DevKitC (WROOM-32, 4 MB flash)** + **IP65+ enclosure** + 5 V power supply
- [ ] **3 × 10 kΩ pull-down resistors** on output pins (GPIO 23, 25, 26)
- [ ] **1 × SHT31 or BME280** I²C air temperature & humidity sensor *(do NOT use BMP280 — no humidity; wired to GPIO 21 SDA / GPIO 22 SCL, cable ≤ 1–2 m)*
- [ ] **2 × DS18B20** waterproof temperature probes (brooder + drinking water, shared cable on GPIO 4) + **1 × 4.7 kΩ pull-up resistor**
- [ ] **3 × Relay modules / contactors** for:
  - [ ] Exhaust fan (+ **RC snubber / varistor** across motor/coil)
  - [ ] Heat lamp (+ **chain, protective guard, and independent hardware thermal cut-out** for fire safety)
  - [ ] Coop lighting
- [ ] **Manual isolators** for mains loads reachable outside the enclosure (`IF-HW-03`)

---

## 5. Soil Irrigation Node *(×1 per garden / water source)*

Reference: [IRRIGATION_NODE.md](IRRIGATION_NODE.md)

- [ ] **1 × ESP32-DevKitC (WROOM-32, 4 MB flash)** + **IP65+ enclosure** + power supply
- [ ] **10 kΩ pull-down resistors** on every valve and pump output pin (`IF-HW-01`)
- [ ] **1 to 12 × Normally-Closed (NC) solenoid valves** (12 V/24 V DC with MOSFET/relay + flyback diodes, OR 24 V AC with relays + RC snubbers — `IF-HW-09`)
- [ ] *(Optional)* **1 × Normally-Closed main valve**
- [ ] **If using a tank/well pump (`source: pump`):**
  - [ ] **1 × Water pump** + motor-rated contactor/relay + **manual isolator** next to pump
  - [ ] **1 × Tank float switch** *(required for pump mode; closes to GND when water is present)*
- [ ] *(Optional, up to 6)* **Capacitive soil-moisture probes** (3.3 V analog on ADC1 pins GPIO 32–36/39 + **100 kΩ pull-down** each; do NOT use bare two-fork resistive probes)
- [ ] *(Optional)* **1 × Flow sensor** (Hall pulse e.g. YF-S201 with 5 V→3.3 V divider, or flow switch)
- [ ] *(Optional)* **1 × Rain sensor** (contact closes to GND while raining; add `10 kΩ` pull-up to 3.3 V if on GPIO 34–39)
- [ ] **1 × Manual shut-off hand valve** on the water supply line

---

## 6. Commissioning Tools & Calibration Supplies

- [ ] **USB data cable** (for initial ESP32 flashing and serial console setup via `esptool` / `miniterm`)
- [ ] **pH calibration buffers:** pH `7.0` and pH `4.0`
- [ ] **EC calibration standard:** `1.413 mS/cm`
- [ ] **Hand-held reference pH & EC meter** (required before enabling automatic dosing)
- [ ] **Reference thermometer & hygrometer** (for verifying DS18B20 and SHT31/BME280 accuracy)
- [ ] **Multimeter** (or oscilloscope/logic analyser for checking `IF-HW-01` boot/reset OFF levels and `NFR-REL-12` watchdog test)
- [ ] **Measuring cup** (for measuring 10 s test doses of each peristaltic pump)

---

## 7. Pre-Commissioning Sign-Off

- [ ] Qualified electrician inspected all mains circuits, MCBs, 30 mA RCDs, contactors, and manual isolators
- [ ] Bare-board watchdog test (`--bench` + `stall`) passed on every ESP32 node before connecting loads
- [ ] 20× power-cycle boot test confirmed no ON pulse > 10 ms on any output pin
- [ ] `firmware/signing_key.pem` backed up safely offline (never stored on the Pi or in Git)
- [ ] Raspberry Pi local time service (`scripts/setup-time.sh`) running so nodes accept commands
