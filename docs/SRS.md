# Software Requirements Specification (SRS)

## Smart Home, Poultry Farm and Hydroponic Lettuce Control and Monitoring System

| Field | Value |
| --- | --- |
| Document ID | SHF-SRS-001 |
| Version | 1.9 (Draft for review) |
| Date | 2026-12-20 |
| Standard | ISO/IEC/IEEE 29148:2018, using the section layout of IEEE 830-1998 |
| Status | Not yet approved. The open decisions in [Appendix A](#appendix-a--open-issues-and-decisions-needed) need an answer before baseline. |

**Revision history**

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-12-17 | First draft |
| 1.1 | 2026-12-17 | Lettuce changed from soil irrigation to hydroponics: FR-IRR withdrawn, FR-HYDRO added. Lessons from a review of reference R10 added: FR-POULTRY-15, FR-POULTRY-16, FR-ADMIN-14, IF-HW-06, IF-HW-07, NFR-REL-10 to NFR-REL-12, NFR-OPS-12 and C-09. FR-ADMIN-13 raised to `Should`. |
| 1.2 | 2026-12-17 | Decision OI-11: dosing pumps will be fitted. FR-HYDRO-16, FR-HYDRO-17 and FR-HYDRO-21 raised to `Must`. |
| 1.3 | 2026-12-17 | Decision OI-10: the system type is NFT. FR-HYDRO-07 (flow detection) raised to `Must`. Longest interval OFF time reduced from 120 to 30 minutes, and longest allowed interruption from 60 to 30 minutes. Dosing now requires detected flow (FR-HYDRO-19). |
| 1.4 | 2026-12-17 | Decision OI-13: backup power for circulation is required. FR-HYDRO-25, IF-HW-08 and OI-15 added; IF-HW-03 now covers isolation of the backup supply. Decision OI-15: the backup runtime is 4 hours. |
| 1.5 | 2026-12-17 | Decision OI-10: there will be two or more reservoirs. FR-HYDRO-26 added; A-02 now assigns one node to each hydroponic zone; IF-HW-08 allows a shared backup supply. |
| 1.6 | 2026-12-17 | Owner decisions for building: one web app with an administration area instead of a separate `frontend-admin`, and delivery in phases, hydroponics first (section 1.2). Repository structure, container list, screens and API summary updated to match. OI-01 decided. No requirement was added, withdrawn or changed in meaning. |
| 1.7 | 2026-12-18 | Decision OI-12 reversed: soil irrigation is in scope again, as section 3.9 (FR-IRR-21 to FR-IRR-45). Water source, number of beds, sensors and watering mode are settings. A-09, IF-HW-09, OI-16 to OI-18, the irrigation screen, API group and defaults added. FR-ADMIN-04, FR-ALERT-13, FR-SCHED-03, section 2.3 and the traceability matrix extended. |
| 1.8 | 2026-12-19 | Water-leak alert added as FR-IRR-46, with its built-in rule in FR-IRR-45, its state in FR-IRR-43 and its fixed time in Appendix B. |
| 1.9 | 2026-12-20 | Cameras are in scope, as section 3.10 (FR-CAM-01 to FR-CAM-14): live view and photos with alerts, for all roles, with any number of cameras up to 16. Recording, sound and image analysis stay out of scope. C-10, A-10, IF-CAM-01, IF-HW-10, NFR-PERF-07, NFR-SEC-16, NFR-SEC-17, NFR-OPS-13, OI-19 to OI-21, the screens, API group, data and defaults added. FR-ADMIN-04, FR-ALERT-13, NFR-SEC-05, NFR-SEC-07 and section 2.3 extended. |

### Contents

1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [Functional Requirements](#3-functional-requirements)
4. [External Interface Requirements](#4-external-interface-requirements)
5. [Non-Functional Requirements](#5-non-functional-requirements)
6. [Data Requirements](#6-data-requirements)
7. [Traceability Matrix](#7-traceability-matrix)
- [Appendix A – Open Issues and Decisions Needed](#appendix-a--open-issues-and-decisions-needed)
- [Appendix B – Default Parameters](#appendix-b--default-parameters)

---

## 1. Introduction

### 1.1 Purpose

This document specifies the functional, interface, data and quality requirements of a self-hosted system that controls and monitors a house, a poultry coop, a hydroponic lettuce installation and the irrigation of plant beds in soil. It is the agreed basis for design, implementation, testing and acceptance.

### 1.2 Scope

The system, referred to as **SHF** (Smart Home and Farm), runs on one Raspberry Pi in Docker containers and communicates with ESP32 nodes over local Wi-Fi using MQTT.

**In scope**

- Manual and scheduled control of lamps, fans, air conditioners and high-power appliances.
- Poultry climate and brooder monitoring, exhaust fan, heat lamp and lighting control.
- Hydroponic lettuce in an NFT system: nutrient circulation, pH, EC, solution temperature and tank monitoring, and automatic dosing of pH and nutrients.
- Soil irrigation of plant beds through valves, from a pump or from mains pressure, by timer or by soil moisture.
- Cameras: live view and photos with alerts, in the app and in Telegram.
- Alert rules, offline detection and Telegram notifications in English and Khmer.
- Administration of users, devices, zones, alert rules, audit log and system health.
- ESP32 firmware behaviour needed for safe operation without the Pi or Wi-Fi.

**Delivery phases**

| Phase | Content | State |
| --- | --- | --- |
| 1 | Sign-in, users, zones, devices, MQTT, live data, alerts, Telegram, hydroponics, administration, node simulator | Built; see `docs/TRACEABILITY.md` |
| 2 | Poultry and house control, schedules | Built with simulated nodes, without air conditioners (OI-07); see `docs/TRACEABILITY.md` |
| 3 | ESP32 firmware, wiring and commissioning on the Raspberry Pi | Firmware of all four node types built (`docs/NODE_FIRMWARE.md`), not yet run on real hardware; wiring and commissioning not started |
| 4 | Soil irrigation (section 3.9): node firmware, server, app, simulator | Built with a simulated node; firmware tested on a PC and in the emulator, not yet on real hardware; see `docs/TRACEABILITY.md` |
| 5 | Cameras (section 3.10): video service, server, app, Telegram photos, simulated camera | Built with a simulated camera, not yet with a real one; see `docs/TRACEABILITY.md` |

**Out of scope for version 1**

- Native iOS or Android applications, voice assistants and cloud hosting.
- Video recording, sound from cameras, motion, person or animal detection, and camera movement (pan, tilt, zoom).
- Door locks, gas or smoke detection, and intrusion alarms.
- Feed, egg, flock-health, sales or inventory management.
- Cooling of the nutrient solution, measurement of individual nutrients (N, P, K), fertiliser injection into irrigation water, and weather forecasts.
- Design or certification of mains electrical installations.

### 1.3 Definitions and Acronyms

| Term | Definition |
| --- | --- |
| ACK | Device message confirming that a specific command was executed or rejected |
| ACL | Access Control List; per-client MQTT topic permissions in Mosquitto |
| Actuator | Device output that changes a physical state: relay, contactor, valve, pump, IR emitter |
| ARQ | Python asynchronous job queue that uses Redis |
| Cycle and soak | Watering in short runs with pauses between them, so that water sinks in instead of running off |
| Circulation | Pumping of nutrient solution from the reservoir past the plant roots and back |
| Bed | Area of soil watered by one irrigation valve, with at most one moisture probe |
| Assumed state | Last commanded state of a device that gives no feedback, such as an IR-controlled AC |
| Dosing | Adding a small measured amount of nutrient, acid or base to the reservoir |
| Dry run | Pump operation without water, which damages the pump |
| EC | Electrical Conductivity; indicates nutrient strength, in mS/cm at 25 °C |
| Fail-safe | Predefined output state or local rule applied when a fault or loss of communication occurs |
| `high_power` | Device class for loads switched through a 16 A–20 A contactor, such as a rice cooker |
| Hysteresis | Gap between ON and OFF thresholds that prevents rapid switching |
| IR | Infrared |
| JWT | JSON Web Token (RFC 7519) |
| Lockout | Waiting time after a dose, so that the solution mixes before the next reading is used |
| LWT | MQTT Last Will and Testament; message the broker publishes when a client disconnects unexpectedly |
| NC valve | Normally-Closed valve; closed when unpowered |
| NFT | Nutrient Film Technique; hydroponic system in which a thin film of solution flows past the roots |
| NVS | ESP32 Non-Volatile Storage |
| Node | One ESP32 controller with its attached sensors and actuators |
| OTA | Over-the-air firmware update |
| PWA | Progressive Web App |
| RBAC | Role-Based Access Control |
| PoE | Power over Ethernet; one cable for network and power |
| RCD / MCB | Residual Current Device / Miniature Circuit Breaker |
| Reservoir | Tank that holds the nutrient solution |
| RTC | Battery-backed Real-Time Clock |
| RTSP | Real-Time Streaming Protocol; the usual way to read video from an IP camera |
| p95 | 95th percentile of measured values |
| Zone | Named physical area, such as "Kitchen", "Coop 1" or "Lettuce System A" |

### 1.4 Intended Audience

| Audience | Main use |
| --- | --- |
| Owner / farm operator | Confirm that requirements match real operation; approve |
| Backend, frontend and firmware developers | Design and implementation |
| Electrician / hardware installer | Sections 2.4 and 4.2 |
| Tester | Acceptance criteria and verification methods |
| System administrator | Sections 3.8, 5.3 and 6 |

### 1.5 References

| Ref | Document |
| --- | --- |
| R1 | ISO/IEC/IEEE 29148:2018, Requirements engineering |
| R2 | IEEE 830-1998, Recommended Practice for SRS (superseded by R1; used for layout only) |
| R3 | OASIS MQTT Version 3.1.1 |
| R4 | RFC 7519 (JWT), RFC 9106 (Argon2) |
| R5 | OWASP Application Security Verification Standard (ASVS) |
| R6 | IEC 60529, Degrees of protection provided by enclosures (IP code) |
| R7 | IEC 60947-4-1, Contactors and motor-starters (utilisation category AC-1) |
| R8 | WCAG 2.2, Level AA |
| R9 | Telegram Bot API documentation |
| R10 | Hydro0x01 (HydroponicOne), open-source hydroponic controller, commit `306d593`, https://github.com/40rbidd3n/Hydro0x01. Design reference only. It has an MIT licence, so its copyright notice must be kept with any copied code. |

### 1.6 Requirement Conventions

- **Identifiers:** `FR-<AREA>-nn` (functional), `NFR-<AREA>-nn` (non-functional), `IF-<AREA>-nn` (external interface). Identifiers are never reused; withdrawn ones are listed in section 3.4.
- **Wording:** "shall" marks a binding requirement.
- **Priority:** `Must` = needed for version 1 acceptance. `Should` = planned for version 1 and may be deferred with owner approval. `Could` = implemented only if time allows.
- **Verification (Ver.):** `T` test, `D` demonstration, `I` inspection, `A` analysis.
- **Time:** all displayed and scheduled times are `Asia/Phnom_Penh` (GMT+7, no daylight saving time).
- **Defaults:** numeric defaults are listed in [Appendix B](#appendix-b--default-parameters) and are configurable unless stated otherwise.

---

## 2. Overall Description

### 2.1 Product Perspective

SHF is a new, stand-alone system. Control, scheduling and monitoring work on the local network without Internet access. Internet is needed only for Telegram messages, remote access through Tailscale, and public NTP servers.

```mermaid
flowchart TB
    U["Users: admin, user, viewer"]
    TS["Tailscale network"]
    TG["Telegram Bot API"]
    NTP["Public NTP servers"]

    subgraph PI["Raspberry Pi 4 or 5 - Docker Compose"]
        NG["nginx - HTTPS reverse proxy"]
        FW["frontend-web - Next.js PWA with administration area"]
        BE["backend - FastAPI"]
        WK["worker - ARQ"]
        PG[("postgres 16")]
        RD[("redis 7")]
        MQ["mosquitto - MQTT 2"]
        CAM["camera service - go2rtc, cameras profile"]
        MON["monitoring profile - Uptime Kuma, Dozzle"]
    end

    subgraph FIELD["Local Wi-Fi - ESP32 nodes"]
        N1["House nodes - lamps, fans, AC IR, cooker"]
        N2["Poultry node - climate, fan, heat lamp, lights"]
        N3["Hydroponic nodes, one per reservoir - pH, EC, tank, circulation, dosing"]
        N4["Irrigation nodes, one per water source - pump, valves, soil moisture"]
    end

    subgraph CAMNET["Local network - IP cameras"]
        C1["Cameras - coop, tanks, garden, house"]
    end

    U -->|"HTTPS and WSS on LAN"| NG
    U -->|"Remote access"| TS
    TS --> NG
    NG --> FW
    NG -->|"/api and /ws"| BE
    BE --> PG
    BE --> RD
    BE <-->|"MQTT"| MQ
    WK --> PG
    WK --> RD
    WK -->|"MQTT commands"| MQ
    WK -->|"HTTPS outbound"| TG
    TG --> U
    MQ <-->|"MQTT"| N1
    MQ <-->|"MQTT"| N2
    MQ <-->|"MQTT"| N3
    MQ <-->|"MQTT"| N4
    NG -->|"Live video, after a permission check"| CAM
    BE -->|"Camera list and photos"| CAM
    CAM -->|"RTSP"| C1
    PI -->|"Time sync"| NTP
    MON -.->|"Health checks"| NG
```

**Repository structure**

| Path | Content |
| --- | --- |
| `docs/` | This SRS and later design, wiring and operating documents |
| `backend/` | FastAPI application, ARQ worker, Alembic migrations |
| `frontend-web/` | Web app (PWA) for operators, with the administration area under `/admin` |
| `mosquitto/` | Broker configuration; the backend manages logins and ACLs through the dynamic security plugin |
| `postgres/` | Database roles and backup script |
| `simulator/` | Simulated nodes for tests and demonstrations |
| `scripts/` | Installation script |
| `firmware/` | ESP32 firmware for house, poultry and hydroponic nodes |
| `nginx/` | Reverse proxy, TLS and security header configuration |

### 2.2 Division of Control Responsibility

Safety functions are placed at the lowest level that can perform them, so that failure of a higher level cannot disable them.

| Level | Component | Responsibility | Works without Pi and Wi-Fi |
| --- | --- | --- | --- |
| 1 | Electrical hardware | MCB, RCD, NC valves, relay pull-down to OFF, manual isolator | Yes |
| 2 | ESP32 firmware | Runtime caps, dry-run interlock, circulation programme, dosing limits, temperature fail-safe, boot state, cached lighting schedule | Yes |
| 3 | Backend and worker | Schedules, alert rules, authorisation, audit | No |
| 4 | Frontends | Display, command entry, confirmation dialogs | No |

### 2.3 User Classes and Permissions

| Role | Typical person | Expected skill |
| --- | --- | --- |
| `admin` | Owner or system administrator | Can follow a technical guide |
| `user` | Family member or farm worker | Uses a smartphone; may read Khmer only |
| `viewer` | Relative, advisor or guest | Uses a smartphone; read only |

| Capability | `admin` | `user` | `viewer` |
| --- | :---: | :---: | :---: |
| View devices, sensors, charts and alerts | Yes | Yes | Yes |
| Watch live cameras and see alert photos | Yes | Yes | Yes |
| Change own password, language and Telegram link | Yes | Yes | Yes |
| Control standard devices | Yes | Yes | No |
| Control `high_power` devices after confirmation | Yes | Yes | No |
| Run or pause nutrient circulation for a limited time | Yes | Yes | No |
| Run or stop an irrigation bed for a limited time | Yes | Yes | No |
| Acknowledge alerts | Yes | Yes | No |
| Create, edit and delete schedules | Yes | Yes | No |
| Create, edit and delete `high_power` schedules | Yes | No | No |
| Change safety limits, programmes, and poultry, hydroponic or irrigation settings | Yes | No | No |
| Give a manual dose, calibrate probes (including soil-moisture probes), use maintenance mode | Yes | No | No |
| Manage users, devices, zones and alert rules | Yes | No | No |
| Add, change, switch off and remove cameras | Yes | No | No |
| View audit log and system health | Yes | No | No |

### 2.4 Operating Environment

| Item | Requirement |
| --- | --- |
| Host | Raspberry Pi 4 (4 GB or 8 GB) or Raspberry Pi 5, active cooling, 64-bit OS |
| Storage | USB SSD, 120 GB or larger, recommended for all persistent data |
| Time zone | `TZ=Asia/Phnom_Penh` on the host and in every container |
| Runtime | Docker Engine with Compose v2; all images available for `linux/arm64` |
| Core containers | `postgres` (16), `redis` (7), `mosquitto` (2), `backend`, `worker`, `frontend-web`, `nginx` |
| Optional profile | `monitoring`: `uptime-kuma`, `dozzle` |
| Optional profile | `cameras`: the camera service (go2rtc) |
| Field network | 2.4 GHz Wi-Fi with RSSI of -70 dBm or better at each node |
| Remote access | Tailscale on the host; no router port forwarding |
| Outdoor equipment | Enclosures rated IP65 or higher, cable glands, internal temperature within component ratings |
| Mains supply | 230 V AC, 50 Hz, single phase |
| Browsers | Current and previous major versions of Chrome (Android and desktop), Safari (iOS) and Edge |

### 2.5 Constraints

| ID | Constraint |
| --- | --- |
| C-01 | The web app uses Next.js App Router, TypeScript, Tailwind CSS, its own component set (`components/ui.tsx`), Lucide Icons, Recharts and `next-intl`. |
| C-02 | The backend uses FastAPI; background work uses ARQ; schema changes use Alembic. |
| C-03 | Nodes are ESP32-based and use MQTT over local Wi-Fi. |
| C-04 | Core functions shall not depend on a cloud service. |
| C-05 | Only one backend process may consume MQTT telemetry, to avoid duplicate readings and alerts. Scaling beyond one process needs a design change. |
| C-06 | The ESP32 ADC2 pins cannot be used for analog readings while Wi-Fi is active; pH, EC and soil-moisture sensors use ADC1 pins or an external ADC. |
| C-07 | The HTTP `Secure` cookie and PWA service worker both require HTTPS, including on the LAN. |
| C-08 | Mains wiring is installed and inspected by a qualified electrician under local rules. |
| C-09 | The firmware MQTT library shall support publishing at QoS 1, retained messages, LWT and payloads of 4 KB. Libraries that publish only at QoS 0, such as PubSubClient, do not meet section 4.3. |
| C-10 | A camera is only for looking. No control, interlock, schedule or alert condition shall depend on a camera or on the camera service. |

### 2.6 Assumptions and Dependencies

| ID | Assumption or dependency |
| --- | --- |
| A-01 | Scale of version 1: up to 30 nodes, 100 devices (sensors and actuators), 20 users and 10 concurrent sessions. |
| A-02 | Each hydroponic zone has its own ESP32 node. The float switch, circulation pump, dosing pumps and probes of the zone are wired to that node, so interlocks do not depend on the network and a node fault affects one zone only. |
| A-03 | Rice cookers have a mechanical switch and heat when power is applied. Cookers with electronic controls do not start by power switching alone. |
| A-04 | AC units accept IR commands and provide no state feedback. |
| A-05 | The Pi, Wi-Fi router and ONT are on a UPS, or the owner accepts loss of remote control during a power cut. |
| A-06 | A Raspberry Pi 4 has no RTC. After a power cut without Internet, its clock may be wrong until time is synchronised (see NFR-REL-06). |
| A-07 | Telegram is reachable from the site and each recipient has started a chat with the bot. |
| A-09 | Each irrigation zone has one water source and its own ESP32 node, which controls the pump, valves and sensors of that source. More beds or probes than one node allows (FR-IRR-22) need a second zone with its own source or a later external ADC (OI-18). |
| A-10 | Cameras are ready-made IP cameras with RTSP and an H.264 stream, on the same local network as the Pi or on a network that the Pi can reach. |
| A-08 | During a mains power cut, circulation runs from its backup supply (IF-HW-08) for a limited time. Alerts during the cut also need the Pi, router and ONT to be on a UPS (A-05). |

---

## 3. Functional Requirements

### 3.1 FR-AUTH – Authentication and Authorisation

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-AUTH-01 | Must | The system shall authenticate users by username and password. There shall be no public self-registration. | Valid credentials return HTTP 200. An unknown username and a wrong password return the same HTTP 401 body. No registration endpoint exists. | T |
| FR-AUTH-02 | Must | On login, the system shall issue a JWT access token valid for 15 minutes and a refresh token valid for 7 days in a cookie with `HttpOnly`, `Secure`, `SameSite=Strict` and `Path=/api/auth`. | The access token is rejected with 401 after 15 minutes (± 5 s). The refresh token is absent from the response body and unreadable by JavaScript. | T |
| FR-AUTH-03 | Must | The system shall rotate the refresh token at each use and revoke the whole token family if a used token is presented again. | Reusing an old refresh token returns 401, and the newest token of that family also returns 401 afterwards. | T |
| FR-AUTH-04 | Must | The system shall enforce the permission matrix in section 2.3 in the backend for every REST and WebSocket operation. | An automated test covers each role for every endpoint. Each disallowed call returns 403 and causes no state change. | T |
| FR-AUTH-05 | Must | The system shall limit failed logins to 5 per username and IP address pair, and 20 per IP address, in 15 minutes. | The 6th attempt for the same pair returns 429 with `Retry-After`, even with the right password. Login works again after the window ends. | T |
| FR-AUTH-06 | Must | The system shall revoke tokens on logout, password change, role change, account disablement and administrator request. | Within 5 s of each event, existing access and refresh tokens return 401 and open WebSocket connections are closed. Logout affects only the current session; the other events affect all sessions of that user. | T |
| FR-AUTH-07 | Must | The system shall require passwords of 12 to 128 characters and reject those on a bundled list of at least 10,000 common passwords. | An 11-character password and a listed password each return 422 with a localised message. | T |
| FR-AUTH-08 | Must | The first `admin` account shall be created from deployment secrets and shall require a password change at first login. | Until the password is changed, every call except password change and logout returns 403. | T |
| FR-AUTH-09 | Must | The system shall prevent removal, disablement or demotion of the last active `admin`. | Each such request returns 409 and the account is unchanged. | T |
| FR-AUTH-10 | Could | The system shall offer TOTP two-factor authentication for `admin` accounts. | With TOTP enabled, a login without a valid 6-digit code returns 401. | T |

### 3.2 FR-HOUSE – House Control

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-HOUSE-01 | Must | The system shall switch each registered lamp and fan ON or OFF individually. | The relay changes state and the UI shows the state reported by the node, within the limits of NFR-PERF-01. | T |
| FR-HOUSE-02 | Must | For each device the UI shall show name, zone, state, online or offline status, and time of last update. | All five items are visible for every device type. Values match the database and the latest MQTT state message. | T |
| FR-HOUSE-03 | Must | A command shall be reported as successful only after the node sends an ACK. Without an ACK within 5 s, the system shall report a timeout and restore the previous state in the UI. | With ACKs blocked, the UI shows "pending", then a localised timeout message at 5 s (± 1 s). The event log records `timeout`. | T |
| FR-HOUSE-04 | Must | The system shall reject commands to an offline node and shall not queue them for later. | The API returns 409 `device_offline`. After the node reconnects, no earlier command is executed. | T |
| FR-HOUSE-05 | Must | The system shall control AC units through an IR blaster: power, temperature from 16 °C to 30 °C in 1 °C steps, and mode (`cool`, `dry`, `fan`, `auto`). | For each configured AC model, every mode and the temperatures 16, 25 and 30 °C are confirmed on the AC display. Out-of-range values return 422. | T, D |
| FR-HOUSE-06 | Must | The UI shall label AC state as "assumed" because IR gives no feedback. | The label is visible in EN and KM on each AC card that has no feedback sensor. | I |
| FR-HOUSE-07 | Could | The system shall confirm AC operation with a current or outlet-temperature sensor. | When fitted, a mismatch between commanded and measured power state lasting 3 minutes raises a `warning`. | T |
| FR-HOUSE-08 | Must | Turning ON a `high_power` device shall require a confirmation that names the appliance and its maximum runtime. The backend shall require a single-use confirmation token valid for 30 s. | An ON request without a token, with an expired token or with a used token returns 428 and the contactor stays open. Turning OFF needs no confirmation. | T |
| FR-HOUSE-09 | Must | The node shall turn OFF each `high_power` device when its maximum runtime ends (default 60 minutes, configurable from 1 to 120 minutes), without needing Wi-Fi or the Pi. | With Wi-Fi disconnected after start, the contactor opens at the set time (± 5 s). Values above 120 minutes are rejected by both backend and firmware. | T |
| FR-HOUSE-10 | Must | Repeated ON commands shall not extend the runtime of a running `high_power` device. | A second ON at minute 30 of a 60-minute run does not change the OFF time. | T |
| FR-HOUSE-11 | Must | The UI shall show the remaining runtime of every running `high_power` device and an OFF control. | Displayed remaining time is within 5 s of the node timer. OFF takes one tap. | T |
| FR-HOUSE-12 | Should | The system shall support a local push-button for lamps and fans that works without Wi-Fi and reports its changes. | With Wi-Fi off the button toggles the load. With Wi-Fi on the UI shows the change within 2 s. | T |
| FR-HOUSE-13 | Should | The system shall let a user switch OFF all lamps and fans in a zone with one action. | All online lamps and fans in the zone turn OFF, and the result lists each device that failed. Poultry and hydroponic devices are excluded. | T |

### 3.3 FR-POULTRY – Poultry Coop

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-POULTRY-01 | Must | The node shall measure ambient temperature and relative humidity with an SHT31 or BME280 at least every 10 s and publish every 30 s. | Over 1 hour, at least 118 of 120 expected messages are stored or aggregated. Readings are within ± 1.0 °C and ± 5 % RH of a reference instrument. | T |
| FR-POULTRY-02 | Must | The node shall measure brooder or drinking-water temperature with one or more DS18B20 probes and publish every 30 s. | Each probe is identified by its ROM address and can be named. Readings are within ± 1.0 °C of a reference at 25 °C and 35 °C. | T |
| FR-POULTRY-03 | Must | The node shall mark readings invalid when the sensor does not respond, the value is outside its physical range, or a DS18B20 returns -127 °C or its 85 °C power-on value. | Unplugging each sensor publishes `quality: "fault"` within 60 s. No fault value appears in charts or triggers a temperature threshold. | T |
| FR-POULTRY-04 | Must | The node shall turn the exhaust fan ON above the high threshold (default 32.0 °C) and OFF below the release threshold (default 30.0 °C), using local firmware logic. | With a simulated sensor, the fan turns ON within 10 s of 32.1 °C, stays ON at 30.5 °C and turns OFF within 10 s of 29.9 °C. | T |
| FR-POULTRY-05 | Must | The rule in FR-POULTRY-04 shall work without Wi-Fi, the broker or the Pi, and after a node restart in that condition. | With the Pi powered off and the node restarted, the fan turns ON within 30 s of boot when ambient temperature is above the threshold stored in NVS. | T |
| FR-POULTRY-06 | Must | The high-temperature fan rule shall take priority over manual and scheduled OFF commands. | An OFF command while the rule is active is rejected with `failsafe_active`, and the UI states the reason. | T |
| FR-POULTRY-07 | Must | If the ambient sensor is faulty for 60 s, the node shall turn the exhaust fan ON (configurable) and raise a `critical` alert. | Unplugging the sensor turns the fan ON within 70 s, and the alert is sent when the system is online. | T |
| FR-POULTRY-08 | Must | The node shall control the heat lamp from the brooder probe: ON at or below setpoint - 1.0 °C, and OFF at or above setpoint + 1.0 °C (setpoint default 32.0 °C, range 20 °C to 35 °C). | The lamp switches at the two limits (± 0.5 °C) with the Pi online and offline. | T |
| FR-POULTRY-09 | Must | The node shall force the heat lamp OFF when the brooder probe is faulty, the probe exceeds 38.0 °C, or ambient temperature exceeds the fan threshold. Manual commands shall not override this. | In each case the lamp is OFF within 10 s of detection and an alert is raised. A manual ON returns `failsafe_active`. | T |
| FR-POULTRY-10 | Must | The system shall run a daily lighting programme with configurable ON time and light hours (default 16 h light and 8 h dark: 05:00 to 21:00). | Lights switch at the set times (± 60 s) on 3 consecutive days. Light hours from 0 to 24 are accepted; other values return 422. | T |
| FR-POULTRY-11 | Must | The node shall store the lighting programme in NVS and continue it without the Pi. After a restart without valid time, it shall keep lights OFF until time is available and then apply the correct state. | With the Pi off for 24 h, lights switch within ± 60 s of schedule. After restart without a time source, lights stay OFF and the local status LED signals a time fault. | T |
| FR-POULTRY-12 | Must | The UI shall show current readings, output states, active fail-safes, and history charts for 24 hours, 7 days and 30 days. | Values match stored data. Each chart marks times when a threshold was exceeded. | T |
| FR-POULTRY-13 | Must | An `admin` shall be able to change thresholds without reflashing. The node shall store them in NVS and report the applied version. | The change is applied within 10 s when online and survives a restart. Values are refused when release threshold is above fan threshold - 0.5 °C. | T |
| FR-POULTRY-14 | Should | The system shall store a brooding programme that changes the heat-lamp setpoint by flock age in days. | With test dates, the setpoint changes at 00:00 on each configured day and is written to `event_logs`. | T |
| FR-POULTRY-15 | Must | A manual command to the exhaust fan or coop lights shall be a temporary override with a duration (default 60 minutes, 1 to 720). The node shall return to automatic control by its own timer, or at once when the user selects "Auto". FR-POULTRY-06 and FR-POULTRY-09 keep priority. | With the Pi off after the command, automatic control resumes at the set time (± 5 s). "Auto" restores it within 2 s. A restart also restores it. The UI shows the remaining override time. | T |
| FR-POULTRY-16 | Must | A fault in one sensor shall affect only the functions that use that sensor. | With the brooder probe unplugged, the fan still follows FR-POULTRY-04. With the ambient sensor unplugged, the heat lamp still follows FR-POULTRY-08 and the lights follow their programme. | T |

### 3.4 FR-HYDRO – Hydroponic Lettuce

Lettuce is grown in a Nutrient Film Technique (NFT) system: a thin film of nutrient solution flows through sloped channels and returns to the reservoir. The roots hold little water, so they dry out soon after flow stops. Each hydroponic zone has one reservoir, one circulation pump and one set of probes. In soil irrigation the safe state is "pump OFF"; here a stopped pump also harms the crop. The pump therefore stops only for a defined reason, restarts by itself when that reason ends, and raises an alert if the stop lasts too long.

This section replaces FR-IRR-01 to FR-IRR-20 of version 1.0, which are withdrawn (see [Withdrawn requirements](#withdrawn-requirements)).

**Circulation**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-HYDRO-01 | Must | The node shall run the circulation pump from a programme stored in NVS: `continuous` (default) or `interval` with ON and OFF minutes, and optional separate day and night values. It shall not need the Pi or Wi-Fi. Without valid time, the day values apply. | With the Pi off for 24 h, interval switching stays within ± 5 s of the programme. A restart without a time source uses the day values. | T |
| FR-HYDRO-02 | Must | After power recovery or restart, the node shall resume the circulation programme without a command, once the float switch reports water. Dosing pumps and the top-up valve shall stay OFF. | In 20 power cuts with the backup supply disconnected, circulation resumes within 30 s of boot each time, with the Pi off. No dosing or top-up output turns ON during boot. | T |
| FR-HYDRO-03 | Must | The node shall prevent pump start and stop a running pump when the float switch reports low water, without needing the Pi. | Opening the float contact while the pump runs stops it within 1 s and raises the tank alert. Run commands return `tank_low`. | T |
| FR-HYDRO-04 | Must | The float circuit shall be wired so that a disconnected or cut cable reads as "low water". | Disconnecting the cable stops the pump and raises the tank alert. | T, I |
| FR-HYDRO-05 | Must | After a low-water stop, the pump shall remain blocked until the float has reported water for 60 s continuously, and shall then resume its programme automatically. | A float toggled every 10 s never allows pump start. After 60 s of steady water the pump restarts within 5 s. | T |
| FR-HYDRO-06 | Must | The system shall raise a `critical` alert when circulation has been stopped, or cannot be confirmed because the node is offline, for longer than the programme allows plus the maximum interruption (default 15 minutes), whatever the cause. | Tank low, pause, maintenance mode and node power loss each raise the alert between 15 and 17 minutes after circulation should have run. | T |
| FR-HYDRO-07 | Must | The node shall measure flow with a flow sensor or flow switch and report a fault when the pump output is ON without flow for 30 s. The pump output shall stay ON, so that a faulty flow sensor cannot stop circulation. | Disconnecting the pump motor raises a `critical` alert within 60 s. Disconnecting only the flow sensor raises the same alert while the pump keeps running. | T |
| FR-HYDRO-08 | Must | A `user` or `admin` shall be able to run the pump during an interval OFF period (1 to 60 minutes) or pause it (1 to 30 minutes, default 10). Each command shall include `duration_sec`, and the node shall return to the programme by its own timer. | Commands without a duration, or outside the range, are rejected by backend and firmware. With Wi-Fi removed after a 10-minute pause starts, circulation resumes at 10 minutes (± 2 s). | T |
| FR-HYDRO-25 | Must | The node shall detect mains loss and low backup battery, keep the circulation programme running, and report the supply state. Mains loss for more than 60 s shall raise a `warning`, and low battery or a disconnected battery a `critical` alert. | Removing mains for 5 minutes does not restart the node or stop the pump, and raises one `warning` and one recovery message. A simulated low battery and an unplugged battery each raise `critical` within 60 s, also while mains is present. | T |

**Reservoir**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-HYDRO-09 | Must | The node shall measure solution temperature with a DS18B20 probe, publish it every 30 s, and raise alerts above the limits in Appendix B. | Readings are within ± 1.0 °C of a reference at 20 °C and 30 °C. Simulated values raise the right severity. | T |
| FR-HYDRO-10 | Should | The system shall measure and show reservoir level in percent and litres from configured tank dimensions. The float switch, not this value, shall remain the dry-run protection. | Level is within ± 5 points of a manual measurement at 25, 50 and 100 %. With the level sensor unplugged, FR-HYDRO-03 still works. | T |
| FR-HYDRO-11 | Could | The node shall top up the reservoir with water through a Normally-Closed valve, stopped by a high-level switch and by a fixed limit of 600 s per fill and one fill per hour. | Removing power closes the valve within 2 s. With the high-level switch disabled, filling stops at 600 s (± 2 s) and raises a `critical` alert. | T |

**pH and EC measurement**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-HYDRO-12 | Must | The node shall measure pH and EC at least every 60 s, each as the median of at least 5 samples. EC shall be in mS/cm, compensated to 25 °C from the solution temperature. | After calibration, readings are within ± 0.2 pH of pH 4.0 and 7.0 buffers, and within ± 0.1 mS/cm of a 1.413 mS/cm standard. | T |
| FR-HYDRO-13 | Must | An `admin` shall be able to calibrate pH with two buffers (7.0 and 4.0) and EC with a dry reading and a known standard, guided by the UI. Calibration values and date shall be stored in NVS and on the server. The UI shall remind after 30 days (configurable). | Calibration survives restart. Two buffer readings too close to separate are refused with a localised message. The reminder appears on day 31. | T |
| FR-HYDRO-14 | Must | The node shall mark pH, EC, temperature and level readings invalid when the sensor does not respond or the value is outside its plausible range (pH 3.0 to 10.0, EC 0.0 to 5.0 mS/cm, solution 0 to 50 °C). A fault in any of them shall not stop circulation. | Each simulated fault publishes `quality: "fault"` within 2 minutes and the pump keeps running. No fault value appears in charts or starts a dose. | T |
| FR-HYDRO-15 | Must | The system shall raise a `warning` when pH or EC is outside its target range for 10 minutes. The EC-high message shall recommend adding water. | A value out of range for 9 minutes raises no alert and for 11 minutes raises one, for each of the four limits. | T |

**Dosing** – each hydroponic zone has four dosing pumps: pH up, pH down, nutrient A and nutrient B.

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-HYDRO-16 | Must | The node shall correct pH by short pulses of the pH-up or pH-down pump, each followed by a mixing lockout. Automatic dosing shall be OFF until an `admin` enables it for the zone. | On a new installation no dose occurs. When enabled, three consecutive valid readings out of range start one pulse (2 s ± 0.2 s), and no other dose starts during the lockout. | T |
| FR-HYDRO-17 | Must | When EC is below its target, the node shall dose nutrient A, wait 5 s or longer, then dose nutrient B. It shall never dose nutrients when EC is high. | Output traces show A, the wait, then B, with no overlap. Simulated high EC starts no dose. | T |
| FR-HYDRO-18 | Must | The firmware shall limit each pulse to 10 s (fixed) and the total ON time of each dosing channel to its daily limit (default 60 s in 24 h of node operation). The total shall be kept in NVS, and a full lockout shall start at every boot. | A direct MQTT command for 60 s is rejected with `duration_out_of_range`. Reaching the daily limit stops that channel and raises a `critical` alert. Restarting the node does not reset the total. | T |
| FR-HYDRO-19 | Must | At most one dosing output shall be ON at any time. Dosing shall be blocked unless the circulation pump is running with flow detected, the float reports water, the controlling sensor is valid, and the node is not in maintenance mode. | Each blocking condition is simulated: no pulse starts, and a running pulse stops within 1 s. | T |
| FR-HYDRO-20 | Must | If 5 consecutive doses do not move the reading towards its target by at least 0.1 pH or 0.05 mS/cm, automatic dosing of that type shall stop and raise a `critical` alert until an `admin` re-enables it. | With a constant simulated reading, dosing stops after the fifth dose and stays stopped after a restart. | T |
| FR-HYDRO-21 | Must | An `admin` shall be able to give one manual dose of 1 to 10 s after a confirmation naming the liquid. All limits and blocks above shall apply. | A `user` receives 403. A dose during the lockout is rejected with `dosing_lockout`. | T |

**Records and display**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-HYDRO-22 | Must | Every dose, circulation stop, pause and calibration shall be recorded with zone, trigger, time, duration, reason, and readings where relevant. The node shall buffer at least 100 records while offline and upload them after reconnection. | With the broker stopped for 2 h, all simulated events appear once, with their original time, after reconnection. | T |
| FR-HYDRO-23 | Must | The UI shall show pH, EC, solution temperature, tank state, pump state with reason, supply state (mains or backup), dosing state with remaining lockout, calibration date, and history charts for 24 hours, 7 days and 30 days. | Values match stored data. Charts mark the target range and each dose. | T |
| FR-HYDRO-24 | Must | An `admin` shall be able to change programmes, targets and dosing settings without reflashing. The node shall store them in NVS and report the applied version. | The change is applied within 10 s when online and survives a restart. A minimum target not below the maximum is refused. | T |
| FR-HYDRO-26 | Must | The system shall support at least 4 hydroponic zones, each with its own programme, targets, calibration, dosing limits and records. A fault, pause, maintenance mode or low tank in one zone shall not affect another. The UI shall show all zones in one overview, and every alert, dose confirmation and calibration screen shall name the zone. | With 4 zones (real or simulated), tank low, a sensor fault, a pause and a node power loss in one zone change no output in the others. A dose sent to one zone is executed only there. The zone name appears on each listed screen in EN and KM. | T |

Automatic dosing decision in the node:

```mermaid
flowchart TD
    A["New pH and EC readings"] --> B{"Automatic dosing enabled?"}
    B -->|"No"| X1["Alert only"]
    B -->|"Yes"| C{"Readings valid, flow detected, tank has water?"}
    C -->|"No"| X2["Block dosing, show reason"]
    C -->|"Yes"| D{"Lockout finished and daily limit OK?"}
    D -->|"No"| X3["Wait, or stop channel and alert at the limit"]
    D -->|"Yes"| E{"pH out of range in 3 readings?"}
    E -->|"Too high"| F1["Pulse pH down"]
    E -->|"Too low"| F2["Pulse pH up"]
    E -->|"In range"| G{"EC low in 3 readings?"}
    G -->|"No"| X4["No dose"]
    G -->|"Yes"| F3["Pulse nutrient A, wait, pulse nutrient B"]
    F1 --> H["Start lockout, record dose"]
    F2 --> H
    F3 --> H
    H --> I{"5 doses without effect?"}
    I -->|"Yes"| X5["Stop dosing, critical alert"]
    I -->|"No"| A
```

#### Withdrawn requirements

| Withdrawn ID | Subject | Replaced by |
| --- | --- | --- |
| FR-IRR-01 to FR-IRR-03 | Soil moisture measurement, calibration, fault detection | FR-HYDRO-12 to FR-HYDRO-14 |
| FR-IRR-04 to FR-IRR-06 | Dry-run protection | FR-HYDRO-03 to FR-HYDRO-05 |
| FR-IRR-07 | Normally-Closed zone valves | FR-HYDRO-11 (top-up valve only) |
| FR-IRR-08 | Valve and pump sequence | None; there are no zone valves |
| FR-IRR-09, FR-IRR-10 | Duration and fixed cycle limit | FR-HYDRO-08, FR-HYDRO-18 |
| FR-IRR-11 | Hardware watchdog | NFR-REL-12 (now for every node) |
| FR-IRR-12 to FR-IRR-15 | Moisture modes, target, rest time, fault policy | FR-HYDRO-01, FR-HYDRO-14 |
| FR-IRR-16, FR-IRR-17 | Manual run, cycle records | FR-HYDRO-08, FR-HYDRO-22 |
| FR-IRR-18 | No moisture increase after a cycle | FR-HYDRO-07, FR-HYDRO-20 |
| FR-IRR-19 | Offline fallback schedule | FR-HYDRO-01 |
| FR-IRR-20 | Zones sharing one pump | None; one pump per zone |

Soil irrigation returned in version 1.7 with new identifiers: see section 3.9, FR-IRR-21 to FR-IRR-46.

### 3.5 FR-SCHED – Scheduling

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-SCHED-01 | Must | Authorised users shall be able to create, view, edit, enable, disable and delete schedules. | Each operation works in the UI and API under the permissions of section 2.3, and takes effect within 5 s. | T |
| FR-SCHED-02 | Must | A schedule shall contain device, action, action parameters, one or more days of the week, time (`HH:MM`, GMT+7), optional duration and enabled flag. | Missing or invalid fields return 422 and name the field. A schedule with no day selected is rejected. | T |
| FR-SCHED-03 | Must | Duration shall be mandatory for `high_power` devices and within the device limit. Circulation pumps, dosing pumps, top-up valves, irrigation pumps and main valves shall not be schedulable, because the node controls them (sections 3.4 and 3.9). Irrigation bed valves follow FR-IRR-41. | Saving without duration, above the limit, or for one of these hydroponic devices returns 422. | T |
| FR-SCHED-04 | Must | The ARQ worker shall execute each due schedule no later than 5 s after its set time. | Over 100 test occurrences, every command is published between 0 and 5 s after the set time. | T |
| FR-SCHED-05 | Must | The worker shall execute each occurrence at most once, including after a worker restart or job retry. | Restarting the worker 20 times around due times produces no duplicate command for the same schedule and time. | T |
| FR-SCHED-06 | Must | An occurrence more than 120 s late shall be recorded as `missed` and not executed. | After a 10-minute worker stop, schedules due in that period are logged as `missed` and no command is sent. | T |
| FR-SCHED-07 | Must | The system shall record the result of each occurrence: `success`, `skipped`, `missed`, `rejected`, `timeout` or `device_offline`. | Each result can be produced in test and appears in the event log with schedule ID and time. | T |
| FR-SCHED-08 | Must | When a duration ends, the node shall turn the device OFF without a second command from the server. | With the worker stopped after start, the device turns OFF at the set duration (± 2 s). | T |
| FR-SCHED-09 | Must | A failed scheduled command for poultry, hydroponic-zone or `high_power` devices shall raise an alert. | Each failed result except `skipped` raises one alert under FR-ALERT-05. | T |
| FR-SCHED-10 | Should | The UI shall warn before saving a schedule that sends a different action to the same device within 60 s of another enabled schedule. | The warning names the other schedule, and the user can cancel or save. | T |
| FR-SCHED-11 | Should | The UI shall show the next 5 occurrences of each enabled schedule. | Times match independent calculation, including across a week boundary. | T |
| FR-SCHED-12 | Must | Schedules for `high_power` devices shall be restricted to `admin` and shall display an unattended-operation warning when saved. | A `user` receives 403. An `admin` must accept the warning, and acceptance is logged. | T |

### 3.6 FR-ALERT – Alerts and Notifications

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-ALERT-01 | Must | The system shall evaluate enabled threshold rules on each valid reading. A rule has metric, operator (`>`, `>=`, `<`, `<=`), threshold, hold time, clear margin, severity, cooldown and recipients. | With a hold time of 60 s, a 30 s exceedance raises no alert and a 61 s exceedance raises one. | T |
| FR-ALERT-02 | Must | Each rule shall have severity `info`, `warning` or `critical`, shown by text and icon as well as colour. | All three are distinguishable in a greyscale screenshot. | I |
| FR-ALERT-03 | Must | A node shall be shown as offline when the broker publishes its LWT or no message arrives for 120 s. | Cutting node power shows "offline" in the UI within 50 s. | T |
| FR-ALERT-04 | Must | The watchdog shall raise an alert when a node has been offline for more than 120 s. | A 100 s outage raises no alert. A longer outage raises one alert between 120 s and 150 s after the node is marked offline. | T |
| FR-ALERT-05 | Must | The system shall use Redis to suppress repeats of the same alert (same rule and device) during its cooldown: default 10 minutes for `critical` and 30 minutes for others. | With a continuous condition for 35 minutes, a `critical` rule sends 4 messages (0, 10, 20, 30 minutes) and a `warning` rule sends 2 (0, 30 minutes). | T |
| FR-ALERT-06 | Must | When the condition clears, the system shall send one recovery message with the duration. | Recovery is sent only after the value passes the clear margin, and only if the alert was sent. | T |
| FR-ALERT-07 | Must | Telegram messages shall use each recipient's `preferred_lang`. Messages to a group chat shall contain both EN and KM text. | An `en` user receives English, a `km` user receives Khmer, and a group receives both, for every alert template. | T |
| FR-ALERT-08 | Must | Each message shall include severity, zone, device, measured value with unit, threshold and GMT+7 time. | All fields are present in both languages for each template. | I |
| FR-ALERT-09 | Must | Failed Telegram sends shall be retried with increasing delay for up to 24 h. Sending shall not block control, ingestion or scheduling. | After a 30-minute Internet outage, pending alerts arrive with their original time within 5 minutes of recovery, and no schedule is late in that period. | T |
| FR-ALERT-10 | Must | If five or more nodes go offline within 60 s, or the broker connection is lost, the system shall send one combined alert. | Stopping Mosquitto with 10 nodes connected sends one message, not 10. | T |
| FR-ALERT-11 | Must | The UI shall list active and past alerts and let a `user` or `admin` acknowledge them. Acknowledgement stops repeats until the condition clears. | The name and time of the acknowledging person are stored, and no repeat is sent after the cooldown. | T |
| FR-ALERT-12 | Must | A user shall link Telegram with a single-use code valid for 10 minutes. The bot shall ignore chats that are not linked. | An expired or used code fails. Messages from an unlinked chat reveal no system data. | T |
| FR-ALERT-13 | Must | Tank low, circulation stopped, mains loss, low backup battery, pH or EC out of range, dosing limit or dosing without effect, sensor fault, fail-safe activation, `high_power` runtime cut-off, scheduled-command failure the irrigation events of FR-IRR-45 and a camera that does not answer (FR-CAM-12) shall have built-in alert rules that can be adjusted but not deleted. | Deleting a built-in rule returns 409. Each event raises its alert on a new installation. | T |
| FR-ALERT-14 | Should | Alert evaluation shall continue if Redis is unavailable, without deduplication. | With Redis stopped, the backend still shows a new threshold alert in the UI. Telegram delivery resumes after Redis returns. | T |
| FR-ALERT-15 | Could | Users shall be able to set quiet hours for `info` and `warning` messages. | During quiet hours only `critical` messages are sent; the others arrive in one summary afterwards. | T |

### 3.7 FR-I18N – Localisation

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-I18N-01 | Must | The web app shall support English (`en`) and Khmer (`km`) using `next-intl`, with locale-prefixed routes. | `/en/...` and `/km/...` render the same page in the right language, and `<html lang>` matches. | T |
| FR-I18N-02 | Must | Users shall be able to switch language from every page without logging in again or losing the current page. | The switch completes in two taps or fewer and keeps the path and query. The options are labelled "English" and "ខ្មែរ". | T |
| FR-I18N-03 | Must | The system shall store `preferred_lang` per user and apply it at login and in Telegram messages. | A user who selects Khmer sees Khmer after logging in on another device. | T |
| FR-I18N-04 | Must | User-visible names of zones, devices and alert rules shall have `name_en` and `name_km`. If one is empty, the other shall be shown. | At least one name is required. Fallback works in both directions. | T |
| FR-I18N-05 | Must | All interface text, validation messages, API error messages and alert templates shall exist in both languages. | The build fails if a key is missing in either language file. No hard-coded user-visible text is found by the lint rule. | T |
| FR-I18N-06 | Must | Khmer text shall use self-hosted Noto Sans Khmer, so that it displays without Internet access. | With Internet disconnected, Khmer text renders in Noto Sans Khmer with no missing-glyph boxes. | T |
| FR-I18N-07 | Must | Khmer text shall use a line height of at least 1.7, a body size of at least 16 px, no added letter spacing, no synthetic italics and no fixed-height container that clips subscripts or vowel signs. | Inspection of all pages at 360 px width shows no clipped marks, split clusters or horizontal scrolling. | I |
| FR-I18N-08 | Must | Dates and times shall be localised, shown in GMT+7, and use the 24-hour format and Western digits (0–9) in both languages. | The same timestamp shows the same time in both languages, whatever the browser time zone. | T |
| FR-I18N-09 | Should | Khmer text shall be reviewed by a fluent Khmer speaker before release. | A signed review list covers all interface strings and alert templates. | I |

Reference Khmer terms, subject to the review in FR-I18N-09:

| English | Khmer |
| --- | --- |
| High temperature | សីតុណ្ហភាពខ្ពស់ |
| Device offline | ឧបករណ៍ដាច់ការតភ្ជាប់ |
| Water tank low | ទឹកក្នុងធុងជិតអស់ |
| Poultry coop | ទ្រុងមាន់ |
| Hydroponics | ការដាំដំណាំក្នុងទឹក |
| Schedule | កាលវិភាគ |

### 3.8 FR-ADMIN – Administration

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-ADMIN-01 | Must | An `admin` shall register a node with a unique device UID, type, zone and names. The system shall create unique MQTT credentials and show the password once. | The node can connect within 10 s of registration without a broker restart. The password cannot be retrieved again. | T |
| FR-ADMIN-02 | Must | An `admin` shall be able to rotate credentials of a node and disable or remove it. | Old credentials are refused and the session is closed within 10 s. History stays available after removal. | T |
| FR-ADMIN-03 | Must | An `admin` shall configure each device: type, output or input channel (GPIO or relay expander), units, limits, calibration and safety class. | Invalid or duplicate channels on a node return 422. The node reports the applied configuration version. | T |
| FR-ADMIN-04 | Must | An `admin` shall create, edit and delete zones of type `house`, `poultry`, `hydroponic` or `irrigation`. | A zone that still contains devices or cameras cannot be deleted (409). | T |
| FR-ADMIN-05 | Must | An `admin` shall create, edit, enable, disable and delete alert rules, and send a test notification. | The test message arrives in Telegram within 10 s and is marked as a test. | T |
| FR-ADMIN-06 | Must | An `admin` shall create, edit, disable and reactivate users, assign roles, reset passwords and revoke sessions. | Each operation works, is logged, and follows FR-AUTH-06 and FR-AUTH-09. | T |
| FR-ADMIN-07 | Must | An `admin` shall view `event_logs` with filters for date, user, device, event type and result, in pages of up to 100 rows. | Filter results match direct database queries. No interface to edit or delete entries exists. | T |
| FR-ADMIN-08 | Should | An `admin` shall export filtered audit entries as CSV in UTF-8 with BOM. | Khmer names display correctly in Microsoft Excel. Exports are limited to 50,000 rows and are logged. | T |
| FR-ADMIN-09 | Must | `GET /api/admin/system/health` shall return host CPU use, temperature, RAM and disk use (from `psutil`) and the status of Postgres, Redis, MQTT and worker heartbeat. | All eight items are present, each with a value and `ok`, `warning` or `critical`. The endpoint responds within 2 s even when a dependency is down. | T |
| FR-ADMIN-10 | Must | The health page shall refresh every 10 s and raise alerts at these limits: CPU temperature 75 °C warning and 80 °C critical; disk 80 % and 90 %; RAM 85 % and 95 % for 5 minutes; worker heartbeat older than 90 s critical. | Simulated values raise the right severity within 60 s of meeting the condition. | T |
| FR-ADMIN-11 | Must | The health page shall show time, size and result of the last backup. | A missing or failed backup in the last 26 h shows `critical`. | T |
| FR-ADMIN-12 | Should | The admin console shall show firmware version, Wi-Fi RSSI, uptime and last restart reason of each node. | Values match the latest heartbeat. RSSI below -80 dBm shows a warning. | T |
| FR-ADMIN-13 | Should | An `admin` shall be able to update node firmware over the local network with signature checking and rollback. The signature shall cover the version, and older versions shall be refused. New firmware shall be confirmed only after it has connected to the broker and passed its sensor and output self-check. | An unsigned image, a changed image and an older signed version are each refused. Firmware that fails to boot or to pass the check within 2 minutes returns to the previous version. Dosing and `high_power` outputs stay OFF during the update. | T |
| FR-ADMIN-14 | Must | An `admin` shall be able to put a node into maintenance mode for 5 to 120 minutes (default 30). Schedules, manual commands and dosing are then blocked and circulation is paused. The poultry rules in FR-POULTRY-04 and FR-POULTRY-07 to FR-POULTRY-09 stay active. The node shall leave the mode by its own timer. The UI shall state that this mode does not isolate power and that the manual isolator (IF-HW-03) must be used before touching equipment. | With Wi-Fi off, normal operation resumes at the set time (± 5 s). The fan still turns ON above its threshold during maintenance. Start and end are logged. The safety text appears in EN and KM. | T |

### 3.9 FR-IRR – Soil Irrigation

Plants grown in soil, such as vegetables in beds, are watered through normally-closed valves, one per bed. The site decides how the water arrives, how many beds there are, which sensors are fitted and how each bed is watered. These are **settings**, changed by an `admin` in the app without new firmware. The safety rules in this section apply to every combination of settings.

Each irrigation zone has one water source and one ESP32 node (A-09). The node controls the pump, if fitted, the main valve, if fitted, and the bed valves, and keeps its rules without the Pi or Wi-Fi. In soil irrigation the safe state is "everything OFF": a missed watering is a smaller harm than a dry-running pump, a burst pipe or a flooded bed.

FR-IRR-01 to FR-IRR-20 of version 1.0 stay withdrawn ([Withdrawn requirements](#withdrawn-requirements)). Identifiers are never reused, so this section starts at FR-IRR-21.

**Configuration**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-IRR-21 | Must | An `admin` shall be able to create zones of type `irrigation` and register one irrigation node per zone. | A second irrigation node in the same zone is refused (409). An irrigation node cannot be placed in a zone of another type. | T |
| FR-IRR-22 | Must | An `admin` shall add, change, disable and remove the parts of an irrigation node, each on its own channel: pump, main valve, bed valves (up to 12), soil-moisture probes (up to 6, each linked to one bed), tank float switch, flow sensor and rain sensor. The node shall apply a new configuration without reflashing and report the applied version. | Each part type can be added and removed. A duplicate channel, a moisture probe on a pin that is not ADC1 (C-06), or more parts than allowed returns 422. The Devices page shows when the node has applied the version. | T |
| FR-IRR-23 | Must | Each zone shall have a **water source** setting: `pump` (from a tank or well) or `mains` (pressure from the supply, valves only). With `pump`, a pump and a tank float switch shall be required. | Saving `pump` without a pump or a float switch returns 422, and the node refuses such a configuration. Changing the source while a bed runs stops the run first. | T |
| FR-IRR-24 | Must | Each bed shall have names in English and Khmer, one valve, an optional moisture probe, and a **mode**: `timer`, `moisture`, or `moisture_timer` (moisture, with the timer as fallback). A bed without a probe shall allow only `timer`. | Choosing a moisture mode for a bed without a probe returns 422. Each mode works with the settings of Appendix B. | T |
| FR-IRR-25 | Must | An `admin` shall be able to change zone and bed settings without reflashing. The node shall store them in NVS, apply them within 10 s when online and report the applied version. | A change survives a restart. A start level that is not below the stop level, or a run limit above the daily limit, returns 422. | T |

**Safety in the node**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-IRR-26 | Must | Bed valves and the main valve shall be normally-closed. At power-up, restart and watchdog reset, every irrigation output shall be OFF, and a run that was interrupted shall not resume. | In 20 power cuts during a run, no output turns ON during boot and the interrupted run is recorded as `interrupted`. Removing power during a run closes the valve within 2 s. | T |
| FR-IRR-27 | Must | The node shall open and close in a fixed order: main valve, then bed valve, then after 2 s the pump; at the end the pump first, then after 2 s the bed valve and the main valve. The pump shall never run while no bed valve is open. | A logic analyser shows the order in 20 runs. Closing every valve by command while the pump runs stops the pump first. | T |
| FR-IRR-28 | Must | With the `pump` source, only one bed shall run at a time. With `mains`, the number of beds that may run together shall be a setting (default 1, at most 4). Further beds that are due shall wait in a queue in order of their start time. | With `pump`, two beds due at the same time run one after the other. With `mains` and a setting of 2, a third due bed waits. | T |
| FR-IRR-29 | Must | With the `pump` source, the node shall prevent pump start, and stop a running pump within 1 s, when the float switch reports low water, without needing the Pi. A cut float cable shall read as low water. After a low-water stop, runs shall stay blocked until the float has reported water for 60 s continuously. | Opening the float contact during a run stops the pump within 1 s, closes the valve and raises the tank alert. A float toggled every 10 s never allows a start. | T |
| FR-IRR-30 | Must | When a flow sensor is fitted and a run shows no flow for 30 s, the node shall stop the run, record `no_flow` and raise a `critical` alert. | Closing a hand valve on the supply during a run stops it within 40 s. Without a flow sensor, no flow check is made and the UI says so. | T |
| FR-IRR-31 | Must | The node shall enforce, per bed, a maximum run time (default 30 minutes, at most 120) and a maximum total per day (default 60 minutes, at most 240), whatever started the run. A fixed firmware limit of 120 minutes per run shall apply even with damaged settings. | A manual run of 60 minutes on a bed limited to 30 stops at 30 minutes (± 2 s). When the daily total is reached, further runs that day are refused with `daily_limit` and one alert is raised. | T |
| FR-IRR-32 | Must | Maintenance mode (FR-ADMIN-14) shall stop any run and block all runs until it ends. | A run in progress stops within 2 s of starting maintenance mode. Timer and moisture starts during the mode are recorded as `skipped`. | T |

**Watering**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-IRR-33 | Must | In `timer` mode, a bed shall run at up to 4 start times per day, each with days of the week and minutes, stored in the node. Timer runs shall continue without the Pi or Wi-Fi, but need valid time. | With the Pi off for 24 h, runs start within ± 5 s of their times. A node without valid time starts no timer run and reports `node_time`. | T |
| FR-IRR-34 | Must | In `moisture` mode, a bed shall start when its moisture has been below the start level for 3 readings in a row, inside the allowed hours, and after the rest time since its last run. It shall stop at the stop level or at the run limit, whichever comes first. | A probe held below the start level starts one run, which stops at the stop level. No second run starts before the rest time ends or outside the allowed hours. | T |
| FR-IRR-35 | Should | A bed may use **cycle and soak**: water for a set number of minutes, pause for a set number of minutes, and repeat until the stop level or the run limit is reached. The pauses shall not count as run time. | With 5 minutes on and 10 minutes off, the valve log shows that pattern and the daily total counts only the ON time. | T |
| FR-IRR-36 | Must | A moisture reading shall be marked as a fault when the probe does not answer or reads outside its calibrated range by more than 10 points; a cut cable shall read as a fault, not as dry soil. A bed in `moisture_timer` mode shall then follow its timer. A bed in `moisture` mode shall not water by moisture, and a `warning` shall be raised. | Unplugging a probe raises the warning within 2 minutes. A `moisture_timer` bed keeps its timer runs; a `moisture` bed starts no run until the probe works again. | T |
| FR-IRR-37 | Must | An `admin` shall calibrate each moisture probe in two steps, dry (in air) and wet (in water), from the zone page. Readings shall be shown in percent between these two values. | Wet and dry values that are less than 10 % of the range apart are refused. After calibration, the probe reads 0 % in air and 100 % in water (± 5 points). | T |
| FR-IRR-38 | Should | When a rain sensor is fitted and reports rain, timer and moisture runs shall be skipped while it does and for the rain hold time afterwards (default 6 hours). Manual runs shall still be allowed. | A wet rain sensor makes due runs record `skipped_rain`. Runs start again after the hold time. | T |
| FR-IRR-39 | Should | When a bed with a working probe has run for its full run time and its moisture rose by less than 2 points, the system shall raise a `warning`; after 3 such runs in a row, a `critical` alert that names the bed, because a valve or pipe may be blocked. | Blocking a bed's valve in test raises the warning after the first run and the critical alert after the third. | T |

**Operation**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-IRR-40 | Must | A `user` or `admin` shall be able to run a bed for 1 to 60 minutes, within its limits, stop a running bed, and stop every bed of the zone with one button. Each run command shall include `duration_sec`, and the node shall end the run by its own timer. | Commands without a duration, or outside the range, are refused by backend and firmware. With Wi-Fi removed after a 10-minute run starts, the valve closes at 10 minutes (± 2 s). | T |
| FR-IRR-41 | Should | A bed valve may be the target of a schedule (FR-SCHED-01) with the action "run" and a mandatory duration. The pump and the main valve shall not be schedulable. Scheduled runs shall count against the bed's daily limit. | A schedule without a duration, or for the pump, returns 422. A scheduled run that would pass the daily limit is refused and recorded as `rejected`. | T |
| FR-IRR-42 | Must | The node shall record every run with bed, trigger (`timer`, `moisture`, `manual`, `schedule`), start time, minutes, result (`done`, `stopped`, `run_limit`, `daily_limit`, `tank_low`, `no_flow`, `interrupted`, `skipped`, `skipped_rain`), and moisture before and after. Records made offline shall be sent later. | Each result can be produced in test and appears once in the zone history with its own time. | T |
| FR-IRR-43 | Must | The UI shall show for each irrigation zone: water source and its state (pump, tank, flow, leak, rain), and for each bed: valve state with the reason, moisture with its fault state, mode, next planned run, minutes used today against the daily limit, last calibration, and moisture charts for 24 hours, 7 days and 30 days that mark each run. | Values match stored data. A bed without a probe shows "No probe" instead of a moisture value. | T |
| FR-IRR-44 | Must | The system shall support at least 4 irrigation zones. A fault, maintenance mode or low tank in one zone shall not affect another zone or any other area of the system. | With 4 simulated zones, a low tank in one zone stops only that zone's runs. | T |
| FR-IRR-45 | Must | Tank low, no flow, water leak, moisture probe fault, daily limit reached, run without moisture increase and an interrupted run shall have built-in alert rules under FR-ALERT-13. | Each event raises its alert on a new installation. Deleting one of these rules returns 409. | T |
| FR-IRR-46 | Should | When a flow sensor is fitted and water flows for 60 s without a gap while every bed valve is closed, the node shall report a leak, and a `critical` alert shall be raised. The leak shall end after 60 s without flow while every bed valve is closed. Flow during maintenance mode shall not count, because taps are opened by hand then. A leak shall not block watering. | With every valve closed, flow raises the alert within 75 s and flow of 50 s does not. The alert clears within 75 s after the flow stops. No leak is reported during a run, in maintenance mode or without a flow sensor. | T |

Watering decision in the node, for one bed:

```mermaid
flowchart TD
    A["Every 10 s"] --> B{"Maintenance mode, rain hold or daily limit reached?"}
    B -->|"Yes"| X1["No start; record skipped when a run was due"]
    B -->|"No"| C{"Mode"}
    C -->|"timer"| T1{"Valid time and a start time is due?"}
    C -->|"moisture or moisture_timer"| M1{"Probe working?"}
    M1 -->|"No, moisture_timer"| T1
    M1 -->|"No, moisture"| X2["No moisture start; warning"]
    M1 -->|"Yes"| M2{"Below start level 3 times, in allowed hours, rest time over?"}
    M2 -->|"No"| X3["Wait"]
    M2 -->|"Yes"| Q
    T1 -->|"No"| X3
    T1 -->|"Yes"| Q{"Water available and a run slot free?"}
    Q -->|"No"| X4["Queue, or stop with tank_low"]
    Q -->|"Yes"| R["Open valves, start pump after 2 s"]
    R --> S{"Stop level, run limit, no flow or low tank?"}
    S -->|"Yes"| E["Stop pump, close valves after 2 s, record the run"]
```

### 3.10 FR-CAM – Cameras

Cameras show what the sensors cannot: the birds, a leak, the state of the plants. The number of cameras and their places differ per site, so an `admin` adds them in the app. All three roles may watch. The system passes the picture on as the camera sends it; it does not record it or examine it.

**Setting up**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-CAM-01 | Must | An `admin` shall add, change, switch off and remove cameras in the app, at most 16, without a change of files and without a restart. A camera has `name_en`, `name_km`, a zone or "no zone", an address, a user name, a password and an order of display. | A new camera shows its picture within 15 s of saving. A 17th camera returns 422. Removing or switching off a camera ends its open live views within 5 s. | T |
| FR-CAM-02 | Must | Before saving, the `admin` shall be able to test the connection. The result shall be a photo, or the reason: address not reachable, sign-in refused, or video format not supported. | Each of the three causes gives its own message in EN and KM within 10 s. | T |
| FR-CAM-03 | Should | A camera may have two streams: a small one for lists and phones, and a large one for full screen. With only one, it shall be used for both. | Opening full screen changes to the large stream. A camera with one stream works in both places. | T |

**Watching**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-CAM-04 | Must | All roles shall see a Cameras page with every camera that is switched on, and the cameras of a zone on the page of that zone. Pages shall first show a still photo at most 60 s old; live video shall start only when the person opens it. | `admin`, `user` and `viewer` can open every camera. A page with 16 cameras starts no video by itself. | T |
| FR-CAM-05 | Must | Live video shall play in the supported browsers (section 2.4) without an extra app, also through Tailscale. | Video plays on Android Chrome, iOS Safari, Edge and desktop Chrome, on the LAN and through Tailscale. | T |
| FR-CAM-06 | Must | A live view shall end by itself after 10 minutes, when its page is closed or hidden, and when the person signs out or is disabled. One press shall continue it. | Each case ends the stream within 10 s. | T |
| FR-CAM-07 | Must | The picture shall show the camera name and its state. Without new frames for 10 s, the app shall say that the picture is not live. An old picture shall never look like a live one. | Disconnecting the camera during a live view shows the message within 15 s. A still photo always shows its time. | T |
| FR-CAM-08 | Must | The system shall not pass on, store or send sound from a camera. | A camera with a microphone gives a stream without an audio track. | T |

**Photos with alerts**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-CAM-09 | Must | When an alert of severity `warning` or `critical` is raised for a zone or one of its devices, the system shall take one photo from each camera of that zone that has "photos with alerts" on, at most 2 cameras in order of display, and keep it with the alert. Repeats and recovery messages shall take no photo. | Raising a coop alert with 3 coop cameras stores 2 photos. The alert page shows them with their time to all roles. | T |
| FR-CAM-10 | Must | The photos shall be sent to the same Telegram recipients as the alert, after its text. The text shall never wait for a photo. A per-camera setting, on by default, shall keep photos of that camera out of Telegram. | With a camera that does not answer, the text arrives as fast as without cameras. With a working one, the photo follows within 15 s. With the setting off, the photo is only in the app. | T |
| FR-CAM-11 | Must | A photo that cannot be taken within 10 s shall be skipped, and the alert shall say that no photo is available. | The alert is stored, shown and sent as usual. | T |

**State and records**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| FR-CAM-12 | Must | The system shall check each camera that is switched on every 60 s. A camera that does not answer for 5 minutes shall raise a `warning` with a built-in rule (FR-ALERT-13). | Unplugging a camera raises one alert after 5 to 7 minutes. It clears within 2 minutes of the camera's return. | T |
| FR-CAM-13 | Must | Adding, changing, switching off and removing a camera, and the start of each live view with its person and camera, shall be recorded in `event_logs`. | Each action gives one entry. No password or full address with a password appears in it. | T |
| FR-CAM-14 | Must | A failure or overload of a camera or of the camera service shall not delay control, readings, schedules or alerts. | With the camera service stopped, and with 8 live views open, NFR-PERF-01 to NFR-PERF-04 still hold. | T |

```mermaid
flowchart LR
    A["Person opens a camera"] --> B{"Signed in, camera on, a view free?"}
    B -->|"No"| X["Message with the reason"]
    B -->|"Yes"| C["Record the view, single-use ticket"]
    C --> D["Video through nginx for at most 10 minutes"]
    E["Alert raised in a zone"] --> F["Send the text at once"]
    E --> G["Take a photo from up to 2 cameras"]
    G -->|"Within 10 s"| H["Keep it with the alert, send it after the text"]
    G -->|"Too late"| I["Alert says: no photo"]
```

---

## 4. External Interface Requirements

### 4.1 User Interfaces

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| IF-UI-01 | Must | The web app shall work at widths from 360 px to 1920 px without horizontal page scrolling. | Verified at 360, 768, 1280 and 1920 px in EN and KM. | T |
| IF-UI-02 | Must | `frontend-web` shall be installable as a PWA. When disconnected it shall show a clear offline banner and disable controls. | Installation succeeds on Android Chrome and iOS Safari. Within 5 s of connection loss, the banner appears and commands cannot be sent. | T |
| IF-UI-03 | Must | The web app shall meet WCAG 2.2 AA, and device controls shall be at least 44 × 44 CSS px. | An automated scan shows no serious or critical issue, and a keyboard-only test completes login, toggle and schedule creation. | T |

The component columns name the type of control, using shadcn/ui names. The app implements them in its own `components/ui.tsx`.

**Operator screens (path `/`)**

| Screen | Main content | Component types |
| --- | --- | --- |
| Login | Credentials, language switch | `Card`, `Form`, `Input`, `Button`, `Select` |
| Dashboard | Zone summaries, active alerts, system state | `Card`, `Badge`, `Alert`, `Tabs`, `Skeleton` |
| House | Lamps, fans, AC, high-power appliances | `Card`, `Switch`, `Slider`, `ToggleGroup`, `AlertDialog`, `Progress` |
| Poultry | Readings, fan, heat lamp, light programme, charts | `Card`, `Badge`, `Switch`, `Chart` (Recharts), `Tabs` |
| Hydroponics | pH, EC, solution temperature, tank, circulation, dosing, history | `Card`, `Progress`, `Badge`, `Dialog`, `AlertDialog`, `Table`, `Chart` |
| Irrigation | Water source state, beds with valve, moisture, mode, next run and minutes today, run and stop, history, settings and probe calibration for `admin` | `Card`, `Badge`, `Progress`, `Dialog`, `AlertDialog`, `Chart` |
| Schedules | List and editor | `Table`, `Sheet`, `Form`, `ToggleGroup`, `Switch`, `AlertDialog` |
| Cameras | Still photo of each camera, live view, full screen, state | `Card`, `Badge`, `Dialog`, `Button` |
| Alerts | Active and past alerts with their photos, acknowledgement | `Table`, `Badge`, `Button`, `Sonner` |
| Profile | Password, language, Telegram link | `Form`, `Select`, `Dialog` |

**Administration area (path `/admin`, visible to `admin` only)**

| Screen | Main content | Component types |
| --- | --- | --- |
| Overview | Node status, alert counts, health summary | `Card`, `Chart`, `Badge` |
| Devices and MQTT | Registration, credentials, configuration, guided calibration, maintenance mode | `Table`, `Dialog`, `Form`, `Tabs`, `AlertDialog` |
| Zones | Zone list and editor | `Table`, `Dialog`, `Form` |
| Cameras | Camera list and editor, connection test, photo settings | `Table`, `Dialog`, `Form`, `Switch`, `AlertDialog` |
| Alert rules | Rule editor, recipients, test send | `Table`, `Sheet`, `Form`, `Switch`, `Select` |
| Users | Accounts, roles, sessions | `Table`, `Dialog`, `DropdownMenu`, `Badge` |
| Audit log | Filtered event viewer, export | `Table`, `Popover`, `Calendar`, `Pagination` |
| System health | Host and service status, backup status | `Card`, `Progress`, `Badge`, `Chart` |
| Navigation (all pages) | Menu, breadcrumbs, language | `Sidebar`, `Breadcrumb`, `DropdownMenu` |

### 4.2 Hardware Interfaces

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| IF-HW-01 | Must | Every actuator output shall be OFF while the ESP32 is unpowered, booting or in reset, through external pull resistors and suitable GPIO selection. Where a relay expander such as the 74HC595 is used, its output-enable pin shall have an external pull-up and shall be enabled only after all outputs are set to OFF. | An oscilloscope or logic analyser shows no ON pulse longer than 10 ms during 20 power cycles. | T |
| IF-HW-02 | Must | High-power loads shall be switched by a contactor rated at least 20 A, AC-1, on a dedicated circuit of at most 16 A continuous load, with an MCB and a 30 mA RCD. Small relay modules shall drive only the contactor coil. | The electrician's inspection record confirms ratings, conductor size and RCD test. | I |
| IF-HW-03 | Must | Each mains-powered load and the circulation pump shall have a manual isolator reachable without opening the controller enclosure. The circulation pump isolator shall disconnect both the normal and the backup supply, and shall be labelled to say so. | Each load is isolated by hand with the controller running. | I, D |
| IF-HW-04 | Must | Outdoor and coop enclosures shall be rated IP65 or higher, and mains and low-voltage wiring shall be physically separated. | Inspection confirms rating marks, glands and separation. | I |
| IF-HW-05 | Must | Inductive loads shall have suppression: a flyback diode for each DC solenoid or DC pump, and an RC snubber or varistor for AC coils and motors. | Inspection confirms the parts. 100 switching cycles cause no ESP32 reset. | I, T |
| IF-HW-06 | Must | pH and EC probe circuits shall be electrically isolated from each other and from the pumps, or sampled in a way that prevents interference. | Putting the EC probe in the tank or switching any pump changes the pH reading by at most 0.1. | T |
| IF-HW-07 | Must | Dosing shall use peristaltic pumps that do not siphon when unpowered. Acid and base shall be kept in labelled, separate, closed containers with spill trays, out of reach of children and animals. | With power off and full containers, no liquid passes in 24 h. Inspection confirms storage and labels. | T, I |
| IF-HW-08 | Must | Each hydroponic zone shall have a backup supply that takes over without interruption and powers the circulation pump, its node, the float switch and the flow sensor for at least the backup runtime (default 4 hours), with the pump running continuously. Zones may share one supply if it is sized for all their pumps running together and each zone has its own fuse. The battery shall be fused, protected from over-discharge, ventilated and kept dry. | With a fully charged battery and mains removed, circulation runs for the set time without a node restart. The test is repeated every 6 months and after each battery change. Inspection confirms fuse, protection and location. | T, I |
| IF-HW-09 | Must | Irrigation valves shall be normally-closed solenoid valves (12 V or 24 V DC, or 24 V AC through a relay), each driven through its own MOSFET or relay with suppression (IF-HW-05). An irrigation pump shall be switched as a motor load with a manual isolator (IF-HW-03). Soil-moisture probes shall be capacitive, powered at 3.3 V, on ADC1 pins (C-06), with a pull-down so that a cut cable reads as a fault (FR-IRR-36). Outdoor parts shall meet IF-HW-04. | Removing power closes every valve. Inspection confirms the valve type, suppression, isolator and enclosure. A cut probe cable reads as a fault. | T, I |
| IF-HW-10 | Must | Cameras outdoors and in the coop shall be rated IP65 or higher and give a picture in the dark. They shall be fixed out of reach of animals, and away from the direct heat of the heat lamp. Ethernet with PoE should be used where a cable can be laid. | Inspection confirms rating and mounting. A photo taken at night shows the area. | I |

| Component | Interface to ESP32 | Notes |
| --- | --- | --- |
| Lamp and fan relays | GPIO through opto-isolated relay | Load current within the relay's rating for that load type |
| 16 A–20 A contactor | GPIO, relay, contactor coil | `high_power` class; see IF-HW-02 |
| IR blaster | GPIO PWM, 38 kHz IR LED with transistor | Line of sight to the AC; typically within 5 m |
| SHT31 or BME280 | I²C, 3.3 V | Shielded from direct sun, water spray and dust |
| DS18B20 | 1-Wire, 4.7 kΩ pull-up | Waterproof probe |
| pH probe with amplifier board | ADC1 input or external ADC | Output limited to 3.3 V; probe kept wet and replaced as the maker advises |
| EC probe with interface board | ADC1 input or external ADC | Output limited to 3.3 V; isolated from the pH circuit (IF-HW-06) |
| Level sensor (FR-HYDRO-10) | Trigger/echo, UART or analog | Echo signal reduced to 3.3 V; not used as dry-run protection |
| Flow sensor or switch (FR-HYDRO-07) | Digital input | Fitted on the supply line to the channels; it does not detect one blocked channel |
| Tank float switch | Digital input with pull-up | Contact closed when water is present (FR-HYDRO-04) |
| 12 V DC NC top-up valve (FR-HYDRO-11) | Output through MOSFET or relay | Separate fused 12 V supply |
| Circulation pump | Output through relay, MOSFET or contactor | Rated for motor starting current. A 12 V or 24 V DC pump can run from the battery without an inverter. |
| Backup battery and charger (IF-HW-08) | Mains-present digital input; battery voltage on ADC1 through a divider | Input signals limited to 3.3 V |
| Peristaltic dosing pumps | Output through MOSFET or relay | One output each for pH up, pH down, nutrient A and nutrient B |
| Relay expander (optional) | 74HC595 or similar | Output-enable pull-up as in IF-HW-01 |
| Irrigation valve (IF-HW-09) | Output through MOSFET or relay | Normally-closed; flyback diode on DC coils, snubber on AC coils |
| Capacitive soil-moisture probe (FR-IRR-37) | ADC1 input | At most 6 per node; calibrated dry and wet |
| Rain sensor (FR-IRR-38) | Digital input with pull-up | Contact closed while wet |

### 4.3 Software and Communication Interfaces

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| IF-API-01 | Must | The backend shall provide a JSON REST API under `/api`, described by OpenAPI 3, with one error format: `code`, `message_en`, `message_km`, `details`. | Contract tests pass for every endpoint. Every 4xx and 5xx response from the API follows the format. | T |
| IF-WS-01 | Must | The backend shall provide `/ws` for live events. Connections shall use a single-use ticket valid for 30 s, not a token in the URL. | Connection without a valid ticket is refused. After a network interruption the client reconnects and reloads current state within 10 s of recovery. | T |
| IF-MQTT-01 | Must | All MQTT traffic shall follow the topic map below, use UTF-8 JSON with `v` (schema version) and `ts` (UTC, ISO 8601), and be validated on receipt. | Malformed, oversized (above 4 KB) or unknown messages are discarded and counted without interrupting the backend or node. | T |
| IF-MQTT-02 | Must | Commands shall include `cmd_id`, `issued_at` and `expires_at` (10 s later), shall not be retained, and shall be sent to clean sessions. A node shall ignore expired, retained and repeated commands. | A retained, an expired and a duplicate command cause no output change. | T |
| IF-TG-01 | Must | The system shall use the Telegram Bot API by outbound HTTPS long polling and message sending, without a public webhook. | Linking and alerts work with no inbound port open to the Internet. | T |
| IF-CAM-01 | Must | The camera service shall read cameras by RTSP with H.264 video and pass it on without converting it, over the WebSocket connection of Nginx on port 443. A camera that offers only H.265 or a maker's cloud service is not supported. | With 4 live views, the camera service uses at most 25 % of one CPU core. No extra port is open. | T |

**REST API summary**

| Group | Endpoints | Minimum role |
| --- | --- | --- |
| Auth | `POST /api/auth/login`, `/refresh`, `/logout`, `/change-password`, `/ws-ticket` | Public for login and refresh; otherwise any |
| Profile | `GET, PATCH /api/me`; `POST, DELETE /api/me/telegram-link` | `viewer` |
| Zones | `GET /api/zones` | `viewer` |
| Devices | `GET /api/devices`, `GET /api/devices/{id}` | `viewer` |
| Commands | `POST /api/devices/{id}/confirm`, `POST /api/devices/{id}/commands`, `POST /api/zones/{id}/all-off` | `user` |
| Readings | `GET /api/devices/{id}/readings?from=&to=&interval=` | `viewer` |
| Hydroponics | `GET /api/hydroponics/zones/{id}`, `GET /api/hydroponics/zones/{id}/events` | `viewer` |
| Hydroponics | `POST /api/hydroponics/zones/{id}/circulation/run`, `/circulation/pause`, `/circulation/resume` | `user` |
| Hydroponics | `PATCH /api/hydroponics/zones/{id}/settings`; `POST /api/hydroponics/zones/{id}/dose`, `/calibrate` | `admin` |
| Poultry | `GET /api/poultry/zones/{id}`, `GET /api/poultry/zones/{id}/events` | `viewer` |
| Poultry | `PATCH /api/poultry/zones/{id}/settings` | `admin` |
| Irrigation | `GET /api/irrigation/zones/{id}`, `GET /api/irrigation/zones/{id}/events` | `viewer` |
| Irrigation | `POST /api/irrigation/zones/{id}/beds/{bed_id}/run`, `/beds/{bed_id}/stop`, `POST /api/irrigation/zones/{id}/stop-all` | `user` |
| Irrigation | `PATCH /api/irrigation/zones/{id}/settings`; `POST /api/irrigation/zones/{id}/beds/{bed_id}/calibrate` | `admin` |
| Schedules | `GET /api/schedules` | `viewer` |
| Schedules | `POST /api/schedules`; `PATCH, DELETE /api/schedules/{id}` | `user` (`admin` for `high_power`) |
| Cameras | `GET /api/cameras`, `GET /api/cameras/{id}/photo`, `GET /api/camera-photos/{id}`; `POST /api/cameras/{id}/live` (single-use ticket) | `viewer` |
| Cameras | `GET, POST /api/admin/cameras`; `PATCH, DELETE /api/admin/cameras/{id}`; `POST /api/admin/cameras/test` | `admin` |
| Alerts | `GET /api/alerts` | `viewer` |
| Alerts | `POST /api/alerts/{id}/ack` | `user` |
| Admin | `/api/admin/users`, `/devices`, `/zones`, `/alert-rules`, `/event-logs` (and `/event-logs/export`) | `admin` |
| Admin | `POST /api/admin/users/{id}/reset-password`, `/revoke-sessions`; `/api/admin/devices/{id}/rotate-credentials`; `/api/admin/alert-rules/{id}/test` | `admin` |
| Admin | `POST /api/admin/devices/{id}/parts`, `DELETE /api/admin/devices/{id}/parts/{part_id}` | `admin` |
| Admin | `POST /api/admin/devices/{id}/maintenance`, `GET` and `POST /api/admin/firmware`, `DELETE /api/admin/firmware/{type}`, `POST /api/admin/devices/{id}/firmware` | `admin` |
| Node | `GET /api/node-firmware/{token}`, also over HTTP; the token is random and valid for 10 minutes | None |
| Admin | `GET /api/admin/system/health` | `admin` |
| Liveness | `GET /api/health`, returning status only, with no version or host data | Public |

**WebSocket events (server to client)**

| Event | Sent when | Main fields |
| --- | --- | --- |
| `device.state` | Node reports an output change | `device_id`, `state`, `source`, `ts` |
| `device.status` | Node goes online or offline | `device_id`, `online`, `ts` |
| `sensor.reading` | New reading arrives | `device_id`, `metric`, `value`, `unit`, `quality`, `ts` |
| `command.result` | ACK, rejection or timeout | `cmd_id`, `result`, `reason` |
| `hydro.circulation` | Circulation starts, stops, pauses or resumes | `zone_id`, `state`, `reason`, `remaining_sec` |
| `hydro.dose` | Dose ends or dosing is blocked | `zone_id`, `channel`, `duration_ms`, `result`, `lockout_sec` |
| `irrigation.run` | A bed run starts, ends or is skipped | `zone_id`, `bed_id`, `trigger`, `result`, `minutes`, `moisture_before`, `moisture_after` |
| `alert.raised`, `alert.cleared`, `alert.acked` | Alert changes | `alert_id`, `severity`, `device_id`, `ts` |
| `schedule.result` | Occurrence completes | `schedule_id`, `result`, `ts` |

**MQTT topic map** (`{uid}` = device UID = MQTT username)

| Topic | Direction | QoS | Retained | Purpose |
| --- | --- | :---: | :---: | --- |
| `shf/v1/{uid}/status` | Node to server; broker for LWT | 1 | Yes | `online` or `offline`; keep-alive 30 s |
| `shf/v1/{uid}/heartbeat` | Node to server | 0 | No | RSSI, uptime, free heap, firmware, every 30 s |
| `shf/v1/{uid}/telemetry` | Node to server | 0 | No | Sensor values with quality |
| `shf/v1/{uid}/state` | Node to server | 1 | Yes | Actual output states and active fail-safes |
| `shf/v1/{uid}/event` | Node to server | 1 | No | Dose and circulation records, faults, fail-safe events |
| `shf/v1/{uid}/ack` | Node to server | 1 | No | Result for a `cmd_id` |
| `shf/v1/{uid}/cmd` | Server to node | 1 | No | Commands |
| `shf/v1/{uid}/config` | Server to node | 1 | Yes | Versioned thresholds, limits, circulation programme and cached schedules |

Example command and ACK:

```json
{"v":1,"cmd_id":"b7c1","issued_at":"2026-12-17T01:30:00Z","expires_at":"2026-12-17T01:30:10Z","channel":"circulation","action":"run","params":{"duration_sec":600}}
```

```json
{"v":1,"cmd_id":"b7c1","ts":"2026-12-17T01:30:00Z","result":"rejected","reason":"tank_low"}
```

**Redis key overview**

| Key pattern | Purpose | Expiry |
| --- | --- | --- |
| `auth:refresh:{family}` | Valid refresh token family (allow-list) | 7 days |
| `auth:deny:{jti}` | Revoked access token | Remaining token life |
| `auth:fail:{user}:{ip}` | Failed login counter | 15 minutes |
| `auth:wsticket:{id}` | WebSocket ticket | 30 s |
| `confirm:{token}` | High-power confirmation | 30 s |
| `dev:state:{uid}`, `dev:last:{uid}` | Latest state and readings | None; rebuilt from MQTT |
| `dev:seen:{uid}` | Last message time | None |
| `alert:cooldown:{rule}:{device}` | Deduplication | Rule cooldown |
| `sched:done:{schedule}:{time}` | Execute-once lock | 24 h |
| `sched:queue`, `sched:cursor` | Due schedules on their way from the worker to the backend, and the last checked time | None |
| `clock:synced`, `worker:clock` | Clock was synchronised since the server started, and its state for the health page | None; 90 s |
| `worker:heartbeat` | Worker liveness, written every 30 s | 90 s |
| `arq:*` | ARQ queue data | Managed by ARQ |

---

## 5. Non-Functional Requirements

### 5.1 Performance and Reliability

**Performance**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| NFR-PERF-01 | Must | Time from tapping a control to displaying the confirmed state shall be at most 500 ms (p95) on the LAN and 1,500 ms (p95) through Tailscale. | 200 toggles per path on the reference Pi 4 (4 GB), at the scale of A-01. | T |
| NFR-PERF-02 | Must | A sensor message shall reach open dashboards within 1 s (p95) of arrival at the broker. | Measured over 1,000 messages with 10 connected clients. | T |
| NFR-PERF-03 | Must | Read endpoints for current state shall use Redis and respond within 200 ms (p95); a 30-day chart shall respond within 1,000 ms (p95). | Load test with 10 concurrent users and 90 days of data. | T |
| NFR-PERF-04 | Must | The system shall process 50 MQTT messages per second for 10 minutes without loss in the backend. | All messages sent are stored, aggregated or counted as rejected. | T |
| NFR-PERF-05 | Should | Dashboard Largest Contentful Paint shall be at most 2.5 s on a mid-range Android phone over LAN Wi-Fi, first visit. | Median of 5 Lighthouse runs with mobile CPU throttling. | T |
| NFR-PERF-06 | Must | All core containers together shall use at most 3.0 GB RAM at the scale of A-01, with a memory limit set for each container. | 24 h soak test on a 4 GB Pi shows no out-of-memory termination. | T |
| NFR-PERF-07 | Must | The system shall carry at least 8 live views at the same time. A further one shall be refused with a clear message. Live video shall start within 5 s and be at most 3 s behind (p95) on the LAN. The camera service shall use at most 256 MB RAM, inside the limit of NFR-PERF-06. | 20 starts on the reference Pi with streams of 1 Mbit/s. | T |

**Reliability and fail-safe behaviour**

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| NFR-REL-01 | Must | Dosing pumps, top-up valves, irrigation pumps and valves, and `high_power` devices shall be OFF after any power recovery or node restart and shall not resume their previous state. | 20 power cuts during operation, with any backup supply disconnected: every such output is OFF after each restart until a new valid command arrives or, for automatic dosing and top-up, the node's own checks and boot lockout have passed. | T |
| NFR-REL-02 | Must | After restart, the poultry fan and heat lamp shall follow local temperature rules, circulation shall follow FR-HYDRO-02, and lamps and house fans shall be OFF unless configured as "restore last state". | Each configured behaviour is verified with and without the Pi. | T |
| NFR-REL-03 | Must | Loss of the Pi, Wi-Fi, broker or Internet shall not disable any level 1 or level 2 function in section 2.2. | Each failure is simulated for 1 h. Runtime caps, dry-run protection, circulation, dosing limits and temperature rules continue to work. | T |
| NFR-REL-04 | Must | After a Pi power cycle, all core services shall be healthy within 180 s without manual action. | 10 consecutive power cycles on the reference Pi, with no database repair needed. | T |
| NFR-REL-05 | Must | Nodes shall reconnect to Wi-Fi and MQTT automatically, using random retry delays from 1 s to 60 s. | All 30 (real or simulated) nodes reconnect within 120 s of the broker becoming available. | T |
| NFR-REL-06 | Must | The Pi shall synchronise time by NTP and provide NTP to the nodes on the LAN. The worker shall not run schedules while the Pi clock is unsynchronised, unless a battery-backed RTC is present. | Clock error is at most 1 s on the Pi and 2 s on nodes. Booting a Pi without Internet or RTC suspends schedules and shows a `critical` status. | T |
| NFR-REL-07 | Must | Each core service shall have a health check and restart automatically after a failure. | Terminating each container's main process restores service within 60 s. | T |
| NFR-REL-08 | Should | Control and monitoring on the LAN shall be available at least 99.5 % of each calendar month, excluding mains outages and planned maintenance. | Calculated from Uptime Kuma records (at most 3.6 h downtime in 30 days). | A |
| NFR-REL-09 | Should | An off-site heartbeat monitor shall report when the Pi itself is offline, because the Pi cannot then send its own alert. | Turning the Pi off produces an external notification within 10 minutes. | T |
| NFR-REL-10 | Must | A sensor fault, repeated errors or loss of communication shall never cause a node to sleep, stop its control loop, or turn OFF coop ventilation or circulation, except for the low-water stop in FR-HYDRO-03. | With all sensors unplugged for 1 h, the node stays online, the fan follows FR-POULTRY-07, and circulation continues while the float reports water. | T |
| NFR-REL-11 | Must | Node settings, calibration and counters shall survive restart, power loss and firmware update. Defaults shall be written only when a value has never been stored or after a factory reset by an `admin`. An acknowledged change shall already be saved. | Changed thresholds and calibration are unchanged after 20 restarts, after one firmware update, and after power is cut immediately following the ACK. | T |
| NFR-REL-12 | Must | The ESP32 hardware watchdog shall reset any node whose control loop stalls for more than 8 s. All outputs shall be OFF during reset, then follow NFR-REL-01 and NFR-REL-02. | A test build that stalls while outputs are ON resets, and all outputs are OFF within 10 s of the stall. | T |

### 5.2 Security

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| NFR-SEC-01 | Must | Mosquitto shall run with `allow_anonymous false` and unique credentials for each node and service. | Connections without credentials or with another node's password are refused. | T |
| NFR-SEC-02 | Must | Mosquitto ACLs shall deny by default. A node may publish only its own `status`, `heartbeat`, `telemetry`, `state`, `event` and `ack` topics, and read only its own `cmd` and `config`. | Node A cannot publish or read any topic of node B and cannot publish to its own `cmd`. | T |
| NFR-SEC-03 | Should | The broker shall support TLS on port 8883. When enabled, nodes shall verify the server certificate. | With TLS enabled, a node refuses a broker with an untrusted certificate. Plain port 1883 can be disabled by configuration. | T |
| NFR-SEC-04 | Must | Passwords shall be hashed with Argon2id (at least 19 MiB memory, 2 iterations, 1 lane) or bcrypt (cost 12 or higher). | Database inspection confirms parameters. No plain-text password occurs in logs, backups or API responses. | I, T |
| NFR-SEC-05 | Must | Postgres, Redis, FastAPI and the web app shall be on an internal Docker network with no published ports. Only Nginx (80, 443) and Mosquitto (1883 or 8883) shall be published. This also holds for the camera service and its own web page. | A port scan from a LAN host finds no other project port, apart from the monitoring exception in NFR-SEC-06. | T |
| NFR-SEC-06 | Must | Uptime Kuma and Dozzle shall be reachable only through the Tailscale interface, shall require login, and shall not be started by default. | Both are unreachable from the LAN address. Neither container runs without the `monitoring` profile. | T |
| NFR-SEC-07 | Must | Only the worker shall have outbound Internet access from the application network, for Telegram. The camera service may connect only to cameras on the local network. | The backend, Postgres, Redis and camera service containers cannot connect to an Internet address. | T |
| NFR-SEC-08 | Must | All browser traffic shall use HTTPS with TLS 1.2 or higher, on both LAN and Tailscale. HTTP shall redirect to HTTPS. | TLS 1.1 is refused, and HTTP returns 301 or 308. Client devices show no certificate warning after documented setup. | T |
| NFR-SEC-09 | Must | Nginx shall send `Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` and `frame-ancestors 'none'`, and hide its version. | Headers are present on pages, API responses and errors. The policy contains no `unsafe-eval` and no wildcard script source. | T |
| NFR-SEC-10 | Must | CORS shall allow only origins listed in configuration. Wildcard origins shall be refused at startup. | A request from an unlisted origin receives no CORS permission. The WebSocket endpoint also rejects unlisted origins. | T |
| NFR-SEC-11 | Must | `event_logs` shall record every login result, command, schedule change, configuration change, user change and fail-safe event, with actor, source IP where applicable, target, result and time. | A test of each event type produces one complete entry. Passwords and tokens never appear. | T |
| NFR-SEC-12 | Must | The application database role shall not be able to update or delete `event_logs`. Only the retention role may remove expired entries. | `UPDATE` and `DELETE` as the application role fail with a permission error. | T |
| NFR-SEC-13 | Must | Secrets shall not be stored in Git or container images. Deployment shall fail if a default or empty secret is detected. | A secret scan of the repository and images finds none. Starting with an example secret stops with a clear message. | T |
| NFR-SEC-14 | Must | The system shall be reachable remotely only through Tailscale, with no router port forwarding. | An external port scan of the site's public IP finds no SHF service. | T |
| NFR-SEC-15 | Should | Container images shall use pinned versions, run as non-root where the image allows it, and be scanned before release. | No image uses `latest`. No known critical vulnerability with an available fix remains. | I |
| NFR-SEC-16 | Must | Camera passwords shall be stored encrypted, with the key outside the database, and shall never be returned by the API or sent to a browser. A browser shall reach video and photos only through Nginx after a check of the person's sign-in. | The API, logs, backups and browser traffic contain no readable camera password. Video and photo addresses without a valid session return 401. | I, T |
| NFR-SEC-17 | Must | Only private IPv4 addresses that are not used by SHF itself shall be accepted for cameras. Cameras should be on their own network or blocked from the Internet, and their factory passwords shall be changed. | `localhost`, container names, Docker addresses and public addresses return 422. The installation record confirms the new passwords. | T, I |

### 5.3 Maintainability and Operations

| ID | Priority | Requirement | Acceptance criteria | Ver. |
| --- | --- | --- | --- | :---: |
| NFR-OPS-01 | Must | Every container shall use the `json-file` log driver with `max-size: 10m` and `max-file: 3`. | `docker inspect` shows the values for every container, including the monitoring profile. | I |
| NFR-OPS-02 | Must | All schema changes shall use Alembic migrations, applied once before the backend and worker start. | An empty database and a copy of the previous release both migrate without error, and `alembic check` reports no difference. | T |
| NFR-OPS-03 | Must | The system shall run a compressed `pg_dump` every night at 02:00 and keep 14 daily and 8 weekly copies. | Files exist after 2 nights. Expired copies are removed only after a newer backup succeeds. | T |
| NFR-OPS-04 | Must | A backup shall be restorable in 30 minutes or less using a written procedure. | A restore to a clean Pi or test host recovers all entities in section 6, verified by row counts. | D |
| NFR-OPS-05 | Should | Encrypted backup copies shall be sent daily to a second device. | With the SSD removed, the latest copy is available elsewhere and is at most 26 h old. | D |
| NFR-OPS-06 | Must | The system shall prune sensor data under the retention policy in section 6.3, once a day, outside backup time. | After the job, no row is older than its limit plus one partition (7 days). API latency stays within NFR-PERF-03 during the job. | T |
| NFR-OPS-07 | Must | The system shall reduce SSD writes: readings stored at most once per minute per metric and inserted in batches; database, Redis and Mosquitto data kept on the SSD; no per-message telemetry logging. | A 24 h soak test at the scale of A-01 writes at most 5 GB to the SSD. | T |
| NFR-OPS-08 | Should | The `monitoring` profile shall provide Uptime Kuma checks for Nginx, backend, Mosquitto and worker status, and Dozzle for live container logs. | `docker compose --profile monitoring up -d` starts both. Stopping a service changes its Uptime Kuma state within 2 minutes. | D |
| NFR-OPS-09 | Must | A new installation shall be completed from the written guide in 60 minutes or less on a prepared Pi, excluding image download or build time. | A person who did not write the guide completes it and passes the health check. | D |
| NFR-OPS-10 | Should | Automated tests shall cover at least 80 % of backend lines, and 100 % of branches in circulation, dosing, runtime-cap and fail-safe decision code, including firmware logic built for a host computer. | The CI coverage report meets both limits. | T |
| NFR-OPS-11 | Must | Backend and worker logs shall be structured JSON with time, level, service and request or command ID. | One command can be followed from API to ACK using its `cmd_id`. | T |
| NFR-OPS-12 | Should | The project shall include a node simulator that follows the MQTT contract in section 4.3 for all three node types, can run at least 30 nodes, and can produce faults such as sensor failure, tank low, missing ACK and disconnection. | The load, reconnection and alert tests in this document run with the simulator and no hardware. | D |
| NFR-OPS-13 | Should | The project shall include a simulated camera that gives an RTSP test picture with the time in it, and can be switched off, refuse the sign-in and stop sending frames. | The FR-CAM tests run without a real camera. | D |

---

## 6. Data Requirements

### 6.1 Entity Summary

| Entity | Purpose | Main attributes |
| --- | --- | --- |
| `users` | Accounts | `id`, `username`, `password_hash`, `role`, `preferred_lang`, `telegram_chat_id`, `is_active`, `must_change_password`, `created_at` |
| `zones` | Physical areas | `id`, `name_en`, `name_km`, `type` (`house`, `poultry`, `hydroponic`, `irrigation`), `settings` |
| `devices` | Nodes and their sensors and actuators | `id`, `parent_id`, `device_uid`, `zone_id`, `name_en`, `name_km`, `type`, `channel`, `safety_class`, `max_runtime_sec`, `config`, `calibration`, `calibrated_at`, `config_version`, `is_enabled`, `last_seen_at` |
| `schedules` | Timed actions | `id`, `device_id`, `action`, `params`, `days_of_week` (1 = Monday to 7 = Sunday), `time_local`, `duration_sec`, `is_enabled`, `created_by` |
| `sensor_readings` | Time-series values | `device_id`, `metric`, `ts`, `value`, `quality` |
| `alert_rules` | Conditions and delivery | `id`, `name_en`, `name_km`, `device_id` or `zone_id`, `metric`, `operator`, `threshold`, `clear_margin`, `hold_sec`, `severity`, `cooldown_sec`, `recipients`, `is_builtin`, `is_enabled` |
| `firmware` | Last uploaded firmware of each type of node | `node_type`, `version`, `size`, `sha256`, `data`, `uploaded_at` |
| `cameras` | Cameras and their settings | `id`, `zone_id` (may be empty), `name_en`, `name_km`, `address`, `address_small`, `username`, `password_encrypted`, `alert_photos`, `telegram_photos`, `sort_order`, `is_enabled`, `last_seen_at` |
| `camera_photos` | Photos taken with alerts; the picture itself is a file on the SSD | `id`, `camera_id`, `alert_id`, `ts`, `file`, `size` |
| `event_logs` | Audit, commands, alerts, doses, circulation stops and schedule results | `id`, `ts`, `event_type`, `severity`, `actor_type`, `actor_id`, `source_ip`, `device_id`, `zone_id`, `result`, `details` |

An hourly summary table derived from `sensor_readings` (minimum, maximum, average and count) supports long-range charts. Alert acknowledgement and recovery are separate `event_logs` entries that refer to the original alert, which keeps the log append-only.

### 6.2 Entity Relationships

```mermaid
erDiagram
    zones ||--o{ devices : contains
    devices ||--o{ devices : "parent node of"
    devices ||--o{ schedules : "is target of"
    devices ||--o{ sensor_readings : produces
    devices ||--o{ alert_rules : "is monitored by"
    zones ||--o{ alert_rules : "is monitored by"
    zones |o--o{ cameras : "is watched by"
    cameras ||--o{ camera_photos : takes
    event_logs ||--o{ camera_photos : "alert has"
    users ||--o{ schedules : creates
    users ||--o{ event_logs : "acts in"
    devices ||--o{ event_logs : "appears in"
```

**Integrity rules**

- Timestamps are stored in UTC (`timestamptz`). `time_local` is wall-clock time in `Asia/Phnom_Penh`.
- `device_uid` and `username` are unique. At least one of `name_en` and `name_km` is present.
- Devices and users referenced by history are deactivated, not physically deleted.
- Enumerated fields, percentage ranges and duration limits are enforced by database constraints as well as API validation.

### 6.3 Retention Policy

| Data | Retention | Method |
| --- | --- | --- |
| `sensor_readings` (1-minute) | 90 days | Weekly partitions removed after expiry |
| Hourly summary | 2 years | Daily deletion job |
| `event_logs` | 365 days | Daily deletion job using the retention role |
| Alert photos | 30 days, and at most 1 GB; the oldest go first | Daily deletion job. Not part of the database backup |
| Live video and the still photos of FR-CAM-04 | Not stored on the SSD | Kept in memory only |
| `schedules`, `alert_rules`, `zones`, `devices`, `users` | Life of the system | Deactivation, or deletion by `admin` where allowed |
| Database backups | 14 daily and 8 weekly | Rotation after a successful backup |
| Container logs | 3 files of 10 MB per container | Docker rotation |

**Volume estimate:** 40 metrics × 1,440 minutes = 57,600 rows per day, or about 5.2 million rows in 90 days. At an assumed 100 to 150 bytes per row including indexes, this is about 0.5 to 0.8 GB.

---

## 7. Traceability Matrix

| Goal | Business goal | Functional requirements | Interface requirements | Non-functional requirements |
| --- | --- | --- | --- | --- |
| BG-1 House | Control home devices safely from a phone | FR-HOUSE-01 to FR-HOUSE-13 | IF-UI-01 to IF-UI-03, IF-HW-01 to IF-HW-05, IF-API-01, IF-WS-01 | NFR-PERF-01, NFR-PERF-05, NFR-REL-01, NFR-REL-02 |
| BG-2 Poultry | Keep birds within safe temperature and light conditions | FR-POULTRY-01 to FR-POULTRY-16 | IF-HW-01, IF-HW-03 to IF-HW-05, IF-MQTT-01 | NFR-PERF-02, NFR-REL-02, NFR-REL-03, NFR-REL-05, NFR-REL-10 to NFR-REL-12 |
| BG-3 Hydroponics | Keep lettuce supplied with correct nutrient solution, without pump damage or overdosing | FR-HYDRO-01 to FR-HYDRO-26 | IF-HW-01, IF-HW-03 to IF-HW-08, IF-MQTT-01, IF-MQTT-02 | NFR-REL-01 to NFR-REL-03, NFR-REL-10 to NFR-REL-12, NFR-OPS-10 |
| BG-4 Scheduling | Run routine actions at the right time | FR-SCHED-01 to FR-SCHED-12, FR-POULTRY-10, FR-POULTRY-11, FR-HYDRO-01 | IF-API-01, IF-MQTT-02 | NFR-REL-04, NFR-REL-06, NFR-REL-07 |
| BG-5 Security | Allow only authorised people and devices, and keep records | FR-AUTH-01 to FR-AUTH-10, FR-ADMIN-01, FR-ADMIN-02, FR-ADMIN-06 to FR-ADMIN-08 | IF-WS-01, IF-MQTT-02, IF-TG-01 | NFR-SEC-01 to NFR-SEC-15 |
| BG-6 Monitoring | Detect faults early and keep the system maintainable | FR-ALERT-01 to FR-ALERT-15, FR-ADMIN-03 to FR-ADMIN-05, FR-ADMIN-09 to FR-ADMIN-14 | IF-WS-01, IF-TG-01 | NFR-PERF-02 to NFR-PERF-04, NFR-PERF-06, NFR-REL-08, NFR-REL-09, NFR-OPS-01 to NFR-OPS-12 |
| BG-7 EN/KH | Let every user work in English or Khmer | FR-I18N-01 to FR-I18N-09, FR-ALERT-07, FR-ALERT-08, FR-ADMIN-08 | IF-UI-01, IF-API-01 | NFR-PERF-05 |
| BG-8 Irrigation | Water plant beds enough, without dry-running the pump, flooding or wasting water | FR-IRR-21 to FR-IRR-46, FR-SCHED-03, FR-ADMIN-04, FR-ALERT-13 | IF-HW-01, IF-HW-03 to IF-HW-05, IF-HW-09, IF-MQTT-01, IF-MQTT-02 | NFR-REL-01 to NFR-REL-03, NFR-REL-10 to NFR-REL-12, NFR-OPS-10 |
| BG-9 Cameras | See the animals, plants and rooms from a phone, and see what happened when an alert comes | FR-CAM-01 to FR-CAM-14, FR-ADMIN-04, FR-ALERT-13 | IF-CAM-01, IF-HW-10, IF-UI-01 to IF-UI-03, IF-TG-01 | NFR-PERF-07, NFR-SEC-05, NFR-SEC-07, NFR-SEC-16, NFR-SEC-17, NFR-OPS-13 |

---

## Appendix A – Open Issues and Decisions Needed

Each item has a working assumption, used in this version until the owner decides.

| ID | Question | Working assumption | Affects |
| --- | --- | --- | --- |
| OI-01 | **Decided 2026-12-17:** where will SHF be built, and as how many web apps? | In this repository, as one web app with an administration area | Repository structure |
| OI-02 | Young chicks may need about 32 °C to 35 °C in the first week, close to or above the 32 °C ambient fan threshold. Is the threshold right for every flock age? | Fan default 32 °C on the **ambient** sensor; heat lamp controlled by a separate **brooder** probe; thresholds adjustable | FR-POULTRY-04, -08, -09, -14 |
| OI-03 | If the ambient sensor fails, should the fan run even on a cool night? | Fan ON, configurable, with a `critical` alert | FR-POULTRY-07 |
| OI-04 | Withdrawn in version 1.1: it concerned soil sensor failure. | Not applicable | None |
| OI-05 | Will the Pi have a battery-backed RTC? | Recommended; otherwise schedules wait for time synchronisation after a power cut without Internet | NFR-REL-06 |
| OI-06 | How will HTTPS certificates be provided on LAN and Tailscale? | A Tailscale certificate for the tailnet name, and a local certificate authority for LAN-only devices | NFR-SEC-08, IF-UI-02 |
| OI-07 | Which AC brands and models must be supported? | To be listed by the owner before firmware design | FR-HOUSE-05 |
| OI-08 | Should `user` accounts be limited to selected zones? | No; all zones are visible in version 1 | FR-AUTH-04 |
| OI-09 | **Decided 2026-12-17:** is the lettuce grown in soil or hydroponically? | Hydroponically | Section 3.4 |
| OI-10 | **Decided 2026-12-17:** which hydroponic system is used, and is there more than one reservoir? Still to confirm: the exact number. | NFT with continuous flow and two or more reservoirs. Each reservoir is one zone with its own node, pump and set of probes. The design covers at least 4. | A-02, FR-HYDRO-01, -06, -07, -26 |
| OI-11 | **Decided 2026-12-17:** will dosing pumps be fitted, or will pH and nutrients be corrected by hand? | Dosing pumps are fitted. Automatic dosing is `Must`, and stays disabled in each zone until an `admin` enables it. | FR-HYDRO-16 to -21, IF-HW-07 |
| OI-12 | **Decided 2026-12-18:** are there other plants grown in soil that need watering? | Yes. Soil irrigation is in scope (section 3.9). The water source, number of beds, sensors and watering mode differ per site and are settings. | Sections 1.2 and 3.9 |
| OI-13 | **Decided 2026-12-17:** does the circulation pump need a backup supply for power cuts? | Yes | IF-HW-08, FR-HYDRO-25, A-08 |
| OI-14 | Are the pH, EC and solution temperature limits in Appendix B right for the lettuce variety and local climate? | Defaults are general starting values, to be confirmed by a grower. Warm solution may trigger the temperature alert often. | FR-HYDRO-09, -15 |
| OI-15 | **Decided 2026-12-17:** how many hours must the backup supply last? | 4 hours | IF-HW-08 |
| OI-16 | Which valves, pumps and water sources will the first irrigation site use? | 12 V DC normally-closed valves; either a 12 V or 24 V DC pump from a tank with a float switch, or mains pressure without a pump. Both are supported by settings. | IF-HW-09, FR-IRR-23 |
| OI-17 | Which soil-moisture probe will be used, and at what depth? | Capacitive probe at root depth, about 10 cm, one per bed; resistive probes are not supported because they corrode | FR-IRR-36, FR-IRR-37 |
| OI-18 | Are more than 6 moisture probes or 12 valves needed on one water source? | No. If yes, a later version adds an external ADC such as the ADS1115 and a relay expander. | A-09, FR-IRR-22 |
| OI-19 | **Decided 2026-12-20:** are cameras needed, how many, and who may watch? | Yes: any number up to 16, added in the app; live view and photos with alerts, no recording; all roles may watch every camera. | Section 3.10 |
| OI-20 | Will there be cameras in living areas? All roles include `viewer`, which may be a guest, and photos may go to a Telegram group. | Cameras start with the coop, tanks and garden. A camera in a living area is fitted only when everyone who lives there agrees, with its Telegram photos switched off. | FR-CAM-04, FR-CAM-10 |
| OI-21 | Which camera model will be bought? | Any model that meets IF-CAM-01; one is bought and tested with the app before the others. | IF-CAM-01, IF-HW-10 |

## Appendix B – Default Parameters

| Parameter | Default | Allowed range | Used in |
| --- | --- | --- | --- |
| Poultry fan ON threshold | 32.0 °C | 26.0 to 38.0 °C | FR-POULTRY-04 |
| Poultry fan release threshold | 30.0 °C | 24.0 °C to ON threshold - 0.5 °C | FR-POULTRY-04, -13 |
| Heat-lamp setpoint | 32.0 °C | 20.0 to 35.0 °C | FR-POULTRY-08 |
| Heat-lamp cut-off | 38.0 °C | Fixed in firmware | FR-POULTRY-09 |
| Lighting programme | 05:00, 16 h | 0 to 24 h | FR-POULTRY-10 |
| High-power runtime | 60 minutes | 1 to 120 minutes | FR-HOUSE-09 |
| Poultry manual override | 60 minutes | 1 to 720 minutes | FR-POULTRY-15 |
| Circulation programme | `continuous` | Interval: ON 1 to 60 minutes, OFF 1 to 30 minutes | FR-HYDRO-01 |
| Maximum circulation interruption | 15 minutes | 5 to 30 minutes | FR-HYDRO-06 |
| Backup runtime | 4 hours | 1 to 24 hours; set by battery size | IF-HW-08 |
| Low-battery alert | Voltage at about 30 % charge | Set at installation for the battery type | FR-HYDRO-25 |
| Manual circulation run | 10 minutes | 1 to 60 minutes | FR-HYDRO-08 |
| Circulation pause | 10 minutes | 1 to 30 minutes | FR-HYDRO-08 |
| pH target range | 5.5 to 6.5 | 4.5 to 7.5 | FR-HYDRO-15, -16 |
| EC target range | 1.2 to 1.8 mS/cm | 0.5 to 3.0 mS/cm | FR-HYDRO-15, -17 |
| Solution temperature alert | 28 °C `warning`, 32 °C `critical` | 20 to 40 °C | FR-HYDRO-09 |
| Dosing pulse | 2 s | 1 to 10 s; the 10 s limit is fixed in firmware | FR-HYDRO-16 to -18 |
| Dosing lockout | 10 minutes | 5 to 120 minutes | FR-HYDRO-16 |
| Wait between nutrients A and B | 5 s | 5 to 300 s | FR-HYDRO-17 |
| Daily dosing limit per channel | 60 s | 5 to 300 s | FR-HYDRO-18 |
| Top-up fill limit | 600 s | Fixed in firmware | FR-HYDRO-11 |
| Calibration reminder | 30 days | 7 to 180 days | FR-HYDRO-13 |
| Maintenance mode | 30 minutes | 5 to 120 minutes | FR-ADMIN-14 |
| Offline alert delay | 120 s | 60 to 3,600 s | FR-ALERT-04 |
| Alert cooldown | 10 minutes `critical`, 30 minutes others | 1 to 1,440 minutes | FR-ALERT-05 |
| Command timeout | 5 s | 2 to 15 s | FR-HOUSE-03 |
| Irrigation run limit per bed | 30 minutes | 1 to 120 minutes; 120 minutes fixed in firmware | FR-IRR-31 |
| Irrigation daily limit per bed | 60 minutes | 1 to 240 minutes, not below the run limit | FR-IRR-31 |
| Beds running together | 1 | Always 1 with a pump; 1 to 4 with mains pressure | FR-IRR-28 |
| Timer start times per bed | None | Up to 4 per day, each with days and 1 to 120 minutes | FR-IRR-33 |
| Moisture start level | 35 % | 10 to 80 % | FR-IRR-34 |
| Moisture stop level | 55 % | Start level + 5 to 95 % | FR-IRR-34 |
| Rest time between moisture runs | 120 minutes | 30 to 1,440 minutes | FR-IRR-34 |
| Allowed hours for moisture runs | 05:00 to 19:00 | Any start and end time; may cross midnight | FR-IRR-34 |
| Cycle and soak | Off; when on, 5 minutes on and 10 minutes off | 1 to 30 minutes on, 1 to 60 minutes off | FR-IRR-35 |
| Rain hold time | 6 hours | 0 to 48 hours | FR-IRR-38 |
| Valve and pump delay | 2 s | Fixed in firmware | FR-IRR-27 |
| No-flow stop | 30 s | Fixed in firmware | FR-IRR-30 |
| Leak detection and its end | 60 s each | Fixed in firmware | FR-IRR-46 |
| Number of cameras | None | 0 to 16 | FR-CAM-01 |
| End of a live view | 10 minutes | Fixed | FR-CAM-06 |
| Photos with alerts; photos in Telegram | On; on | On or off per camera | FR-CAM-09, FR-CAM-10 |
| Camera-offline alert | 5 minutes | 2 to 60 minutes | FR-CAM-12 |
| Age and size of kept photos | 30 days, 1 GB | 1 to 365 days, 0.1 to 10 GB | Section 6.3 |
| Low-water release | 60 s of steady water | Fixed in firmware | FR-IRR-29 |

The hydroponic defaults are starting values. Dose size and lockout depend on reservoir volume, pump flow and concentrate strength. Before automatic dosing is enabled, they shall be set on site from measured test doses, with the pH and EC checked by a hand-held meter.
