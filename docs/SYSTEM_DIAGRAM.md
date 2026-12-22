# SHF System & Device Connection Diagrams

Visual overview of how the **Raspberry Pi server**, **local network**, and **all four ESP32 zone types** connect together ([SRS.md](SRS.md) v1.9, [HARDWARE_CHECKLIST.md](HARDWARE_CHECKLIST.md)).

---

## 1. Full System & All Zones Overview

```mermaid
flowchart TB
    subgraph USERS["Users & External"]
        PHONE["Phones & Tablets (LAN HTTPS)"]
        REMOTE["Remote Access (Tailscale VPN)"]
        TG["Telegram Bot (Polling or Webhook, EN / KM)"]
        FB["Facebook Messenger (Graph API Webhook & Alerts, EN / KM)"]
    end

    subgraph POWER["Central Power & Network"]
        UPS["UPS Backup Power"]
        WIFI["2.4 GHz Wi-Fi Router / AP (-70 dBm or better)"]
    end

    subgraph PI["Raspberry Pi 4 / 5 (Docker Compose + USB SSD + RTC)"]
        NGINX["Nginx Reverse Proxy (:443 Web/Admin, :8443 Viewer/User)"]
        FW["frontend-web (:3000 Admin & Operator)"]
        FV["frontend (:3002 Viewer / User Mobile UI)"]
        BE["FastAPI Backend (:8000 API, WS, MQTT, Webhooks)"]
        WK["ARQ Worker (Schedules, Watchdog, Telegram & Facebook)"]
        PG[("PostgreSQL 16 (Data & Nightly Backup)")]
        RD[("Redis 7 (Live Cache, Locks, Queues)")]
        MQ["Mosquitto MQTT Broker (:1883 / :8883 TLS)"]
        NTP["Local NTP Server (chrony)"]
        CAM["Camera Service (go2rtc, no own port)"]
    end

    subgraph ZONES["All 4 Farm & Home Zone Types (ESP32 Nodes on Wi-Fi)"]
        Z_HYDRO["Hydroponic Zones (2 to 4+ Reservoirs, 1 ESP32 each)"]
        Z_HOUSE["House Zones (1 ESP32 per area, up to 14 outputs)"]
        Z_POULTRY["Poultry Coop Zones (1 ESP32 per coop)"]
        Z_IRR["Soil Irrigation Zones (1 to 4 Gardens, 1 ESP32 each)"]
    end

    IPCAM["IP Cameras (0 to 16, RTSP H.264)"]

    PHONE -->|"HTTPS / WSS"| NGINX
    REMOTE -->|"Tailscale"| NGINX
    NGINX --> FW
    NGINX --> FV
    NGINX -->|"/api, /ws & /camera-live"| BE
    BE -->|"Photos & live video"| CAM
    CAM -->|"RTSP on the LAN"| IPCAM
    BE --> PG
    BE --> RD
    BE <-->|"MQTT"| MQ
    WK --> PG
    WK --> RD
    WK -->|"HTTPS Outbound (Alerts & Photos)"| TG
    WK -->|"HTTPS Outbound (Graph API)"| FB
    TG -.->|"Optional Webhook (/api/webhooks/telegram)"| NGINX
    FB -.->|"Webhook (/api/webhooks/facebook)"| NGINX
    UPS -.->|"Backup Power"| PI
    UPS -.->|"Backup Power"| WIFI
    MQ <-->|"Local Wi-Fi"| WIFI
    NTP -.->|"Time Sync"| WIFI
    WIFI <-->|"MQTT shf/v1/{uid}/..."| Z_HYDRO
    WIFI <-->|"MQTT shf/v1/{uid}/..."| Z_HOUSE
    WIFI <-->|"MQTT shf/v1/{uid}/..."| Z_POULTRY
    WIFI <-->|"MQTT shf/v1/{uid}/..."| Z_IRR
```

---

## 2. Device Connections Inside Each Zone

### A. Hydroponic Zone (1 ESP32 per Reservoir)

```mermaid
flowchart LR
    subgraph H_IN["Inputs / Sensors"]
        H_FL["Tank Float Switch (GPIO 33, Closed = Water)"]
        H_FLOW["Flow Sensor / Switch (GPIO 26)"]
        H_TEMP["DS18B20 Solution Temp (GPIO 4, 4.7k pull-up)"]
        H_PH["pH Probe + Amp (GPIO 34, 100k pull-down)"]
        H_EC["Isolated EC Probe + Amp (GPIO 35, 100k pull-down)"]
        H_LVL["Optional Level A02YYUW (GPIO 27)"]
        H_MAINS["Mains Opto-Isolator (GPIO 25)"]
        H_BATV["Battery Voltage Divider (GPIO 32)"]
        H_HFL["Optional High-Level Float (GPIO 22)"]
    end

    H_MCU["ESP32 WROOM-32 (Hydroponic Node)"]

    subgraph H_OUT["Outputs (10k Pull-Down on All Pins)"]
        H_PUMP["Circulation Pump (GPIO 23) + Dual Isolator"]
        H_PHU["pH Up Peristaltic Pump (GPIO 16)"]
        H_PHD["pH Down Peristaltic Pump (GPIO 17)"]
        H_NA["Nutrient A Peristaltic Pump (GPIO 18)"]
        H_NB["Nutrient B Peristaltic Pump (GPIO 19)"]
        H_TOP["Optional Top-Up NC Valve (GPIO 21)"]
    end

    H_BAT["4-Hour Backup Battery + Charger (Fused)"]

    H_FL --> H_MCU
    H_FLOW --> H_MCU
    H_TEMP --> H_MCU
    H_PH --> H_MCU
    H_EC --> H_MCU
    H_LVL --> H_MCU
    H_MAINS --> H_MCU
    H_BATV --> H_MCU
    H_HFL --> H_MCU

    H_MCU --> H_PUMP
    H_MCU --> H_PHU
    H_MCU --> H_PHD
    H_MCU --> H_NA
    H_MCU --> H_NB
    H_MCU --> H_TOP

    H_BAT -.->|"Uninterrupted 4h Power"| H_MCU
    H_BAT -.->|"Uninterrupted 4h Power"| H_PUMP
```

### B. House Zone (1 ESP32 per Area, up to 14 Outputs)

```mermaid
flowchart LR
    BTN["Optional Local Push-Buttons (Lamps & Fans Only)"] --> MCU_H["ESP32 WROOM-32 (House Node)"]

    subgraph HOUSE_OUT["Outputs (10k Pull-Down on All Pins)"]
        LAMP["Relay Modules -> Lamps"]
        FAN["Relay Modules + RC Snubber -> Fans"]
        APPL["Relay Coil -> 20A AC-1 Contactor -> High-Power Appliance"]
    end

    SAFETY["Dedicated 16A Circuit: MCB + 30mA RCD + Manual Isolator"]

    MCU_H --> LAMP
    MCU_H --> FAN
    MCU_H --> APPL
    SAFETY -.->|"Mains Protection"| APPL
```

### C. Poultry Coop Zone (1 ESP32 per Coop)

```mermaid
flowchart LR
    subgraph P_IN["Sensors"]
        P_AIR["SHT31 / BME280 Air Temp & RH (I2C GPIO 21/22)"]
        P_BROOD["DS18B20 Brooder Temp Probe (GPIO 4)"]
        P_WATER["DS18B20 Drinking Water Probe (GPIO 4)"]
    end

    P_MCU["ESP32 WROOM-32 (Poultry Node in IP65 Box)"]

    subgraph P_OUT["Outputs (10k Pull-Down + Manual Isolators)"]
        P_FAN["Exhaust Fan Relay + RC Snubber (GPIO 23)"]
        P_HEAT["Heat Lamp Relay + Hardware Thermal Cut-Out (GPIO 25)"]
        P_LIGHT["Coop Lights Relay (GPIO 26)"]
    end

    P_AIR --> P_MCU
    P_BROOD --> P_MCU
    P_WATER --> P_MCU

    P_MCU --> P_FAN
    P_MCU --> P_HEAT
    P_MCU --> P_LIGHT
```

### D. Soil Irrigation Zone (1 ESP32 per Garden / Water Source)

```mermaid
flowchart LR
    subgraph I_IN["Sensors (Dynamic GPIO Assignment)"]
        I_MOIST["Up to 6 Capacitive Soil Moisture Probes (ADC1 GPIO 32-36, 39)"]
        I_FLOAT["Tank Float Switch (Required for Pump Mode)"]
        I_FLOW["Optional Flow Sensor / Switch"]
        I_RAIN["Optional Rain Sensor"]
    end

    I_MCU["ESP32 WROOM-32 (Irrigation Node in IP65 Box)"]

    subgraph I_OUT["Outputs (10k Pull-Down, 2s Sequencing)"]
        I_PUMP["Water Pump Contactor/Relay + Isolator (Pump Mode)"]
        I_MAIN["Optional Normally-Closed Main Valve"]
        I_BEDS["1 to 12 Normally-Closed Bed Solenoid Valves"]
    end

    I_MOIST --> I_MCU
    I_FLOAT --> I_MCU
    I_FLOW --> I_MCU
    I_RAIN --> I_MCU

    I_MCU --> I_PUMP
    I_MCU --> I_MAIN
    I_MCU --> I_BEDS
```
