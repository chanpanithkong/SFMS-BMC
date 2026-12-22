# SHF Hardware, Device Checklist & Budget Guide

Complete procurement checklist, recommended parts, supplier links, estimated USD prices, and pre-commissioning checks for the **Smart Home, Poultry Farm, Hydroponic Lettuce, and Soil Irrigation System** ([SRS.md](SRS.md) v1.9, [SYSTEM_DIAGRAM.md](SYSTEM_DIAGRAM.md)).

> **Safety (`C-08`, `IF-HW-02`–`04`):** All 230 V AC mains wiring, MCBs, 30 mA RCDs, contactors, and manual isolators must be installed and inspected by a qualified electrician.
>
> **Pricing Note:** Prices below are approximate retail estimates in **USD** (excluding shipping, import duties, and electrician labour). Commodity electrical items (MCBs, RCDs, contactors, cables, IP65 boxes, UPS, water pipes) are usually cheaper and faster to buy at a local electrical/hardware shop.

---

## Budget Summary (Minimum 4-Area Setup vs Full Setup)

*Minimum 4-Area Setup = 1× Server + 2× Hydroponic reservoirs + 1× House area + 1× Poultry coop + 1× Garden irrigation (4 beds) + Commissioning tools.*

| Area / Category | Minimum / Starter (USD) | Recommended / Full (USD) | Notes |
| --- | :---: | :---: | --- |
| 1. Central Server & Network (Pi + SSD + UPS + Router) | $245 | $380 | Pi 4/5, USB SSD, RTC, UPS, 2.4 GHz AP |
| 2. Hydroponic Nodes (**×2 reservoirs**) | $480 | $740 | Includes pH, isolated EC, 4× dosing pumps, 4 h battery backup per set |
| 3. House Control Node (**×1 area**) | $65 | $135 | ESP32, relays, 1× 20 A contactor + MCB/RCD, isolators |
| 4. Poultry Coop Node (**×1 coop**) | $70 | $125 | ESP32, IP65 box, SHT31, 2× DS18B20, relays, thermal cut-out |
| 5. Soil Irrigation Node (**×1 garden, 4 beds**) | $115 | $240 | ESP32, IP65 box, 4× NC valves, float, soil probes, optional flow/rain |
| 6. Commissioning Tools & Calibration Supplies | $65 | $120 | Buffers, reference pH/EC meter, multimeter, thermometer |
| **Subtotal (Core System, no cameras)** | **~$1,040** | **~$1,740** | Ready to run all 4 areas |
| 7. Optional IP Cameras (**×2 cameras**; max 16) | $100 | $140 | RTSP + H.264 (buy 1 first and test) |
| **Grand Total (with 2 cameras)** | **~$1,140** | **~$1,880** | Add ~10–15% buffer for shipping, wires, connectors & electrician |

*Scaling tip: Each additional hydroponic reservoir adds **~$240–$370** (less if sharing a central 12 V LiFePO4 battery bank). Each additional irrigation bed valve adds **~$12–$25**.*

---

## Quick Count Summary (Minimum Full 4-Area Setup)

| Item | Minimum Qty | Notes |
| --- | :---: | --- |
| Raspberry Pi 4 (4/8 GB) or Pi 5 (8 GB) | 1 | Central server (Docker Compose) |
| USB SSD (≥ 120 GB) | 1 | Persistent storage & nightly backups |
| ESP32-DevKitC (WROOM-32, 4 MB flash) | 5 | 2× Hydroponics, 1× House, 1× Poultry, 1× Irrigation *(max 30 nodes)* |
| IP65+ Weatherproof Enclosures | 4+ | Hydroponic, coop, garden, outdoor nodes |
| IP Cameras (optional) | 0 to 16 | RTSP with H.264; buy and test one first (`OI-21`) |

---

## 1. Central Server & Network

| Done | Item & Specification | Qty | Est. Unit (USD) | Est. Total (USD) | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | :---: | --- |
| [ ] | **Raspberry Pi 5 (8 GB)** *(or Pi 4 4/8 GB)*, 64-bit OS | 1 | $75 – $95 | $75 – $95 | [Raspberry Pi Official](https://www.raspberrypi.com/products/raspberry-pi-5/) · [Adafruit](https://www.adafruit.com/category/105) · [CanaKit](https://www.canakit.com/raspberry-pi-5-8gb.html) |
| [ ] | **Official 27 W USB-C PSU + Active Cooler / Case** | 1 | $25 – $35 | $25 – $35 | [Raspberry Pi Accessories](https://www.raspberrypi.com/products/) · [Adafruit](https://www.adafruit.com/category/105) |
| [ ] | **USB SSD (≥ 120 GB, e.g. 240–256 GB SATA/NVMe + USB 3.0 enclosure)** | 1 | $25 – $45 | $25 – $45 | [Amazon Search](https://www.amazon.com/s?k=256gb+external+usb+3.0+ssd) / Local PC shop |
| [ ] | **Battery-backed RTC** *(Pi 5 has built-in RTC — just add ~$5 RTC battery; Pi 4 needs DS3231 I²C module)* (`NFR-REL-06`) | 1 | $5 – $12 | $5 – $12 | [Raspberry Pi RTC Battery](https://www.raspberrypi.com/products/rtc-battery/) · [Adafruit DS3231](https://www.adafruit.com/product/3013) |
| [ ] | **UPS (600 VA – 1000 VA)** for Pi + Wi-Fi router + ONT *(required for Telegram/Facebook alerts during power cuts — `A-05`)* | 1 | $65 – $110 | $65 – $110 | [Amazon Search](https://www.amazon.com/s?k=APC+600VA+UPS) / Local computer shop |
| [ ] | **2.4 GHz Wi-Fi Router / Access Point** *(verify RSSI −70 dBm or better at every node)* | 1 | $35 – $70 | $35 – $70 | [Amazon Search](https://www.amazon.com/s?k=tp-link+2.4ghz+wifi+access+point) / Local electronics shop |
| [ ] | **32 GB microSD card** *(optional, for bootloader / backup)* | 1 | $8 – $12 | $8 – $12 | Local shop |

---

## 2. Hydroponic Lettuce Node *(×1 set per reservoir — minimum 2 reservoirs, designed for 4+)*

Wiring & commissioning guide: [HYDRO_NODE.md](HYDRO_NODE.md)

| Done | Item & Specification | Qty / Tank | Est. Unit (USD) | Est. Total / Tank | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | :---: | --- |
| [ ] | **ESP32-DevKitC-32E (WROOM-32, 4 MB flash)** *(avoid WROVER on default GPIO 16/17)* | 1 | $8 – $10 | $8 – $10 | [DigiKey](https://www.digikey.com/en/products/filter/rf-evaluation-and-development-kits-boards/859?s=N4IgTCBcDaILIFkByBDAzgJRAFgIwA4AWAVgDYAOAJgEYB2ARhAF0BfIA) · [Mouser](https://www.mouser.com/c/?q=ESP32-DevKitC-32E) |
| [ ] | **IP65+ Enclosure + Cable Glands** *(separate mains & low-voltage wiring)* | 1 | $12 – $25 | $12 – $25 | [Amazon Search](https://www.amazon.com/s?k=ip65+waterproof+junction+box+cable+glands) / Local electrical shop |
| [ ] | **12 V DC Power Supply (5 A)** + **12 V→5 V Buck Converter** *(for ESP32 & dosing pumps)* | 1 | $12 – $20 | $12 – $20 | [Amazon Search](https://www.amazon.com/s?k=12v+5a+dc+power+supply+din+rail) |
| [ ] | **12 V DC Brushless Circulation Pump** *(continuous-duty 24/7, e.g. JT-500 / TOPSFLO)* (`IF-HW-08`) | 1 | $12 – $35 | $12 – $35 | [Amazon Search](https://www.amazon.com/s?k=12v+brushless+dc+water+pump+continuous+duty) · [AliExpress](https://www.aliexpress.com/w/wholesale-12v-brushless-dc-water-pump-hydroponic.html) |
| [ ] | **12 V 20 Ah LiFePO4 Backup Battery + 12 V Charger + Fuse** *(4 h backup; may be shared across tanks with 1 fuse per zone)* | 1 | $60 – $120 | $60 – $120 | [Amazon Search](https://www.amazon.com/s?k=12v+20ah+lifepo4+battery+charger) / Local solar/battery shop |
| [ ] | **Manual Isolator Switch** *(disconnects BOTH mains and battery supply, mounted outside box — `IF-HW-03`)* | 1 | $8 – $15 | $8 – $15 | Local electrical shop |
| [ ] | **Mains-Present Opto-Isolator** *(220 V AC detection module to GPIO 25)* + **Voltage Divider (100 kΩ + 10 kΩ + 100 nF, GPIO 32)** | 1 | $3 – $6 | $3 – $6 | [Amazon Search](https://www.amazon.com/s?k=ac+220v+optocoupler+detection+module) |
| [ ] | **Tank Float Switch** *(stainless or PP, contact **closed while water is present**, GPIO 33)* | 1 | $4 – $10 | $4 – $10 | [Amazon Search](https://www.amazon.com/s?k=water+level+float+switch+stainless) |
| [ ] | **Hall Flow Sensor (e.g. YF-S201)** or **Flow Switch** *(GPIO 26, divide 5 V signal to 3.3 V)* | 1 | $5 – $10 | $5 – $10 | [Amazon Search](https://www.amazon.com/s?k=yf-s201+water+flow+sensor) |
| [ ] | **DS18B20 Waterproof Temp Probe** *(1 per cable, GPIO 4 + 4.7 kΩ pull-up)* | 1 | $3 – $8 | $3 – $8 | [DFRobot](https://www.dfrobot.com/product-689.html) · [Adafruit](https://www.adafruit.com/product/381) |
| [ ] | **Gravity Analog pH Sensor V2 (`SEN0161-V2`)** *(probe + board ≤ 3.0 V, GPIO 34 + 100 kΩ pull-down)* | 1 | $30 – $40 | $30 – $40 | [DFRobot SEN0161-V2](https://www.dfrobot.com/product-1782.html) · [Mouser](https://www.mouser.com/c/?q=SEN0161-V2) |
| [ ] | **Gravity Analog EC Sensor V2 (`DFR0300`)** *(probe + board ≤ 3.0 V, GPIO 35 + 100 kΩ pull-down)* | 1 | $50 – $75 | $50 – $75 | [DFRobot DFR0300](https://www.dfrobot.com/product-1123.html) · [RobotShop](https://www.robotshop.com/search?q=DFR0300) |
| [ ] | **Gravity Analog Signal Isolator (`DFR0504`)** *(mandatory electrical isolation between pH and EC — `IF-HW-06`)* | 1 | $18 – $25 | $18 – $25 | [DFRobot DFR0504](https://www.dfrobot.com/product-1621.html) · [RobotShop](https://www.robotshop.com/search?q=DFR0504) |
| [ ] | **12 V DC Peristaltic Dosing Pumps** *(pH Up, pH Down, Nutrient A, Nutrient B — non-siphoning, e.g. Kamoer NKP)* | 4 | $10 – $24 | $40 – $96 | [Amazon Search (Kamoer 12V)](https://www.amazon.com/s?k=kamoer+12v+peristaltic+dosing+pump) · [DFRobot DFR0523](https://www.dfrobot.com/product-1698.html) |
| [ ] | **MOSFET Driver Modules + Flyback Diodes (1N4007 / 1N5819)** + **5× 10 kΩ Pull-Down Resistors** *(GPIO 23, 16–19)* | 5 | $1.50 – $3 | $8 – $15 | [Amazon Search](https://www.amazon.com/s?k=mosfet+driver+module+3.3v+arduino) |
| [ ] | **Chemical Containers + Spill Trays** *(4× closed, labelled bottles)* | 4 | $2 – $4 | $8 – $16 | Local hardware / farm shop |
| [ ] | *(Optional)* **A02YYUW Waterproof Ultrasonic Level Sensor (`SEN0311`)** *(UART TX to GPIO 27)* | 1 | $16 – $26 | $16 – $26 | [DFRobot SEN0311](https://www.dfrobot.com/product-1930.html) · [DigiKey](https://www.digikey.com/en/products/result?keywords=SEN0311) |
| [ ] | *(Optional)* **Auto Top-Up Kit**: 12 V DC **Normally-Closed** Solenoid Valve (GPIO 21) + High-Level Float Switch (GPIO 22) + MOSFET (`FR-HYDRO-11`) | 1 | $18 – $35 | $18 – $35 | [U.S. Solid Valves](https://ussolid.com/collections/solenoid-valves) · [Amazon Search](https://www.amazon.com/s?k=12v+dc+normally+closed+solenoid+valve+1%2F2+inch) |

---

## 3. House Control Node *(×1 per house area, up to 14 outputs)*

Wiring & commissioning guide: [HOUSE_NODE.md](HOUSE_NODE.md)

| Done | Item & Specification | Qty | Est. Unit (USD) | Est. Total (USD) | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | :---: | --- |
| [ ] | **ESP32-DevKitC-32E (WROOM-32, 4 MB flash)** + Enclosure + 5 V PSU | 1 | $15 – $25 | $15 – $25 | [DigiKey](https://www.digikey.com/en/products/result?keywords=ESP32-DEVKITC-32E) · [Mouser](https://www.mouser.com/c/?q=ESP32-DevKitC-32E) |
| [ ] | **Opto-Isolated Relay Modules** *(4-ch or 8-ch, rated for lamps & fans)* + **10 kΩ Pull-Down Resistors** (`IF-HW-01`) | 1 – 2 | $6 – $15 | $6 – $25 | [Amazon Search](https://www.amazon.com/s?k=4+channel+opto+isolated+relay+module+5v) |
| [ ] | **RC Snubber / Varistor Modules** *(across fan/motor loads — `IF-HW-05`)* | 2 – 4 | $2 – $4 | $4 – $16 | [Amazon Search](https://www.amazon.com/s?k=rc+snubber+circuit+module+relay) |
| [ ] | **Per High-Power Appliance** *(e.g. rice cooker — `IF-HW-02`)*: **20 A AC-1 DIN Contactor** + **Dedicated ≤ 16 A MCB & 30 mA RCD** + **Manual Isolator** | 1+ | $35 – $60 | $35 – $60 | Local electrical shop (Schneider / ABB / Chint) |
| [ ] | *(Optional)* **Local Momentary Push-Buttons** *(lamps & fans only; never high-power appliances)* | 2 – 6 | $2 – $4 | $4 – $20 | Local electrical shop |
| [ ] | *(Deferred — `OI-07`)* **38 kHz IR Blaster LED + Transistor** *(wait until AC models are confirmed)* | — | ~$3 | — | Deferred |

---

## 4. Poultry Coop Node *(×1 per coop)*

Wiring & commissioning guide: [POULTRY_NODE.md](POULTRY_NODE.md)

| Done | Item & Specification | Qty | Est. Unit (USD) | Est. Total (USD) | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | :---: | --- |
| [ ] | **ESP32-DevKitC-32E (WROOM-32, 4 MB flash)** + **IP65+ Enclosure** + 5 V PSU | 1 | $22 – $35 | $22 – $35 | [DigiKey](https://www.digikey.com/en/products/result?keywords=ESP32-DEVKITC-32E) + Local IP65 box |
| [ ] | **SHT31 Weatherproof Air Temp & Humidity Sensor (`SEN0385` or Adafruit SHT31-D)** *(GPIO 21/22, cable ≤ 1–2 m; do NOT use BMP280)* | 1 | $15 – $20 | $15 – $20 | [DFRobot SEN0385](https://www.dfrobot.com/product-2110.html) · [Adafruit SHT31-D](https://www.adafruit.com/product/2857) |
| [ ] | **DS18B20 Waterproof Temp Probes** *(1× brooder + 1× drinking water on shared GPIO 4 + 4.7 kΩ pull-up)* | 2 | $3 – $8 | $6 – $16 | [DFRobot](https://www.dfrobot.com/product-689.html) · [Adafruit](https://www.adafruit.com/product/381) |
| [ ] | **3× Relay Modules / Contactors** *(Exhaust fan + RC snubber, Heat lamp, Coop lights — GPIO 23, 25, 26 + 10 kΩ pull-downs)* | 1 set | $12 – $25 | $12 – $25 | Local electrical shop / [Amazon Search](https://www.amazon.com/s?k=4+channel+relay+module+rc+snubber) |
| [ ] | **Heat Lamp Safety Hardware**: Chain, protective metal guard, **independent mechanical thermostat / thermal cut-out**, and **manual isolators** (`IF-HW-03`) | 1 set | $15 – $30 | $15 – $30 | Local farm / electrical shop |

---

## 5. Soil Irrigation Node *(×1 per garden / water source)*

Wiring & commissioning guide: [IRRIGATION_NODE.md](IRRIGATION_NODE.md)

| Done | Item & Specification | Qty | Est. Unit (USD) | Est. Total (USD) | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | :---: | --- |
| [ ] | **ESP32-DevKitC-32E (WROOM-32, 4 MB flash)** + **IP65+ Enclosure** + **12 V / 24 V PSU** | 1 | $25 – $40 | $25 – $40 | [DigiKey](https://www.digikey.com/en/products/result?keywords=ESP32-DEVKITC-32E) + Local IP65 box |
| [ ] | **Normally-Closed (NC) Solenoid Valves** *(1 to 12 beds, 12 V/24 V DC + flyback diodes OR 24 V AC + RC snubbers — `IF-HW-09`)* | 4 *(1–12)* | $12 – $25 | $48 – $100 | [U.S. Solid Valves](https://ussolid.com/collections/solenoid-valves) · [Amazon Search](https://www.amazon.com/s?k=12v+dc+normally+closed+solenoid+valve+1%2F2+inch) |
| [ ] | **MOSFET / Relay Driver Channels + 10 kΩ Pull-Down Resistors** *(1 per valve + pump)* | 1 set | $8 – $18 | $8 – $18 | [Amazon Search](https://www.amazon.com/s?k=8+channel+relay+module+opto+isolated) |
| [ ] | *(Optional)* **Normally-Closed Main Valve** | 1 | $15 – $25 | $15 – $25 | [U.S. Solid Valves](https://ussolid.com/collections/solenoid-valves) |
| [ ] | *(If `source: pump`)* **Water Pump Contactor/Relay + Manual Isolator + Tank Float Switch** *(closes to GND when water present)* | 1 set | $20 – $40 | $20 – $40 | Local electrical / plumbing shop |
| [ ] | *(Optional, up to 6)* **Capacitive Soil Moisture Probes (`SEN0193`)** *(3.3 V on ADC1 GPIO 32–36/39 + 100 kΩ pull-down; never bare two-fork resistive probes)* | 2 – 4 | $5.50 – $6.50 | $11 – $26 | [DFRobot SEN0193](https://www.dfrobot.com/product-1385.html) |
| [ ] | *(Optional)* **Flow Sensor (YF-S201 + 5 V→3.3 V divider)** *(enables leak & no-flow detection)* | 1 | $5 – $10 | $5 – $10 | [Amazon Search](https://www.amazon.com/s?k=yf-s201+water+flow+sensor) |
| [ ] | *(Optional)* **Rain Sensor** *(contact closes to GND while raining)* | 1 | $5 – $15 | $5 – $15 | [Amazon Search](https://www.amazon.com/s?k=rain+sensor+switch+irrigation) |
| [ ] | **Manual Shut-Off Hand Valve** *(on main supply pipe)* | 1 | $5 – $10 | $5 – $10 | Local plumbing shop |

---

## 6. Optional: IP Cameras *(0 to 16, `IF-HW-10`, `IF-CAM-01`)*

| Done | Item & Specification | Qty | Est. Unit (USD) | Est. Total (USD) | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | :---: | --- |
| [ ] | **PoE Option (Best Reliability):** **Reolink RLC-510A** (bullet) or **RLC-520A** (dome) — native RTSP + H.264, sub-stream, IP66/67, night vision | 1 – 16 | $55 – $70 | $55 – $140 *(for 2)* | [Reolink RLC-510A](https://reolink.com/product/rlc-510a/) · [Reolink RLC-520A](https://reolink.com/product/rlc-520a/) |
| [ ] | **Wi-Fi / Budget Option:** **TP-Link Tapo C310** — RTSP + H.264, IP66, night vision, Wi-Fi or Ethernet (DC powered, non-PoE) | 1 – 16 | $45 – $55 | $45 – $110 *(for 2)* | [TP-Link Tapo C310](https://www.tapo.com/en/product/smart-camera/tapo-c310/) |
| [ ] | *(If using PoE)* **4-Port or 8-Port PoE Switch** + Cat5e/Cat6 outdoor cable | 1 | $35 – $60 | $35 – $60 | [Amazon Search](https://www.amazon.com/s?k=tp-link+5+port+poe+switch) / Local IT shop |

**Camera checklist before buying more than one:**
- [ ] Must support **RTSP + H.264** on the local network (avoid cloud-only or H.265-only cameras)
- [ ] Assign a **fixed IP address** in the router, set a **new password**, and **block Internet access** for each camera in the router
- [ ] Buy **1 camera first** and verify with **Test connection** under **Administration → Cameras**

---

## 7. Commissioning Tools & Calibration Supplies

| Done | Item & Specification | Qty | Est. Unit (USD) | Where to Buy / Reference Link |
| :---: | --- | :---: | :---: | --- |
| [ ] | **USB Data Cable** *(for ESP32 flashing and serial console setup)* | 1 | $4 – $8 | Local shop |
| [ ] | **pH Calibration Buffers (pH 7.0 & pH 4.0)** + **EC Standard (1.413 mS/cm)** | 1 set | $12 – $20 | [Amazon Search](https://www.amazon.com/s?k=ph+7.0+4.0+calibration+buffer+1413+ec+solution) / Hydroponic shop |
| [ ] | **Hand-Held Reference pH & EC Meter** *(required before enabling automatic dosing)* | 1 | $20 – $45 | [Amazon Search](https://www.amazon.com/s?k=digital+ph+ec+meter+hydroponics) |
| [ ] | **Reference Thermometer & Hygrometer** *(verify DS18B20 and SHT31 accuracy)* | 1 | $8 – $15 | Local shop / Amazon |
| [ ] | **Digital Multimeter** *(verify `IF-HW-01` boot/reset OFF levels & `NFR-REL-12` watchdog)* | 1 | $15 – $30 | Local electrical shop |
| [ ] | **Measuring Cup (100 mL)** *(calibrate 10 s test doses of each peristaltic pump)* | 1 | $2 – $5 | Local shop |
| [ ] | **Resistor Assortment Kit** *(4.7 kΩ, 10 kΩ, 100 kΩ + 100 nF capacitors)* + **WAGO / terminal blocks** | 1 | $8 – $15 | [Amazon Search](https://www.amazon.com/s?k=resistor+kit+4.7k+10k+100k) |

---

## 8. Pre-Commissioning Sign-Off

- [ ] Qualified electrician inspected all mains circuits, MCBs, 30 mA RCDs, contactors, and manual isolators
- [ ] Bare-board watchdog test (`--bench` + `stall`) passed on every ESP32 node before connecting loads
- [ ] 20× power-cycle boot test confirmed no ON pulse > 10 ms on any output pin
- [ ] `firmware/signing_key.pem` backed up safely offline (never stored on the Pi or in Git)
- [ ] Raspberry Pi local time service (`scripts/setup-time.sh`) running so nodes accept commands
- [ ] Telegram (polling or webhook) and/or Facebook Messenger webhook tested with a test alert from **Administration → Alert rules**
