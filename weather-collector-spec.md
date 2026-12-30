# Weather collector: move off HiveMQ Cloud and MicroPython improvements

Input for Claude Code with GitHub Spec Kit, run inside the `weather-collector-py` repository (`lucasfmarconi/weather-collector-py`). All paths below are relative to that repository's root unless they name the reference project.

Prepared 2026-12-29 from:

- `weather-collector-py` on `main` (last commit `5481688`, 2026-11-12, "Update readme").
- The reference project `lucasfmarconi/watering-control-py` (the mulberry/HiGrow sensor), which already moved to **EMQX Cloud** in November 2026 and has the patterns this spec reuses.
- HiveMQ's retirement emails (2026-10-01, 2026-11-25, final reminder 2026-12-18) and a Trello card from 2026-11-12.

Anything marked **OPEN** needs the owner's answer, during `/speckit.clarify` at the latest. No secrets are in this file: hosts, users and passwords are placeholders.

---

## 0. How to use this file with Spec Kit

The broker move has a hard deadline (HiveMQ Cloud Serverless stops accepting connections after **2026-12-31**); the improvements do not. Run them as **two Spec Kit features** so the urgent one can ship alone:

| Feature | Scope | Deadline |
|---|---|---|
| `001-broker-migration` | Section 3 | Before 2026-12-31 |
| `002-firmware-improvements` | Section 4 | None |

For each feature (command names depend on your Spec Kit version: `/speckit.specify` or `/speckit-specify`, and so on):

1. `/speckit.specify` with that feature's section, plus Sections 1, 2, 5 and 6 as shared context.
2. `/speckit.clarify` to settle the **OPEN** items.
3. `/speckit.plan`, `/speckit.tasks`, `/speckit.implement`.

Section 6 (constraints) is a good starting point for `/speckit.constitution` if the repo has none yet.

---

## 1. Background

- `weather-collector-py` is MicroPython firmware for an ESP32 with a DHT11 (temperature and humidity), an optional 16x2 I2C LCD and the onboard LED. It publishes readings to an MQTT broker over TLS and accepts control messages (restart, blink, force a read, change timings). It is mains-powered and runs a continuous loop (no deep sleep).
- HiveMQ announced that **HiveMQ Cloud Serverless (including Pay-As-You-Go) is retired on 2026-12-31**. After that date clusters stop accepting connections and are shut down, and cluster data is permanently deleted during the first week of January 2027. HiveMQ offers a free "Migration package" (100 connections / 100 msg/s for 12 months, then a free Lab plan).
- The owner confirmed (2026-12-29) that **this board is the one still on HiveMQ Cloud**. The mulberry sensor (`watering-control-py`) already runs on an **EMQX Cloud Serverless** deployment created 2026-11-12, verifying the broker certificate against DigiCert Global Root G2.
- A Trello card from 2026-11-12 ("Deploy HiveMQ instance on Hetzner server", due 2026-12-31) considered a self-hosted broker on the owner's Hetzner server. On 2026-12-29 the owner chose the existing EMQX Cloud deployment instead (Section 3).

---

## 2. Current state (as read from `main`)

### Files

| Path | Role / notes |
|---|---|
| `boot.py` | Wi-Fi STA connect in an **unbounded** loop (no timeout), then `ntptime.settime()` with **no error handling** |
| `main.py` | LCD init, DHT11, MQTT connect/publish/subscribe, control handling, main loop; everything runs at import |
| `lcd/lcd_api.py`, `lcd/machine_i2c_lcd.py` | Vendored HD44780/PCF8574 driver (dhylands/python_lcd); leave as is |
| `deploy.sh` | `ampy put` wrapper: `config.py`, `boot.py`, `main.py`, `lcd/*` |
| `readfile.py` | Debug helper that prints `boot.py` from the board |
| `config.py` | Gitignored; template only in the README (no `config.example.py`) |
| `umqtt/simple.py` | Gitignored; copied to the board by hand |
| `requirements.txt` | 70+ pinned packages, mostly unrelated (pandas, numpy, ipython, paho-mqtt...), and `certifi @ file:///private/tmp/...` which breaks `pip install` on any other machine |
| `Pipfile` | Empty package list, Python 3.12; duplicates the role of `requirements.txt` |
| `.ampy` | Serial settings, no secrets |
| `.claude/settings.local.json` | Allows `Bash(screen *)` |

No tests exist.

### Hardware (fixed)

| Function | GPIO |
|---|---|
| DHT11 data | 17 |
| LCD I2C SDA / SCL (SoftI2C, 400 kHz) | 21 / 22, address 0x27 |
| Status LED | 2 |

### Config keys used today (`config.py`)

`WIFI_SSID`, `WIFI_PASSWORD`, `MQTT_USER`, `MQTT_PASS`, `MQTT_SERVER`, `MQTT_CLIENT_ID`, `MQTT_TOPIC_PUB` (README example `sensors/air-sensors/dht11`), `MQTT_TOPIC_DEVICES_SUB` (README example `devices/weather-collector`), `LOOP_TIME` (10), `DHT11_WAIT_TIME` (15). `TZ_OFFSET` is hardcoded in `main.py` (UTC-3). There is **no port key**: `umqtt.simple` picks its default TLS port.

### Broker connection (`main.py: connect_to_mqtt_broker`)

- `ssl.SSLContext(PROTOCOL_TLS_CLIENT)` with `verify_mode = ssl.CERT_NONE`: **the broker certificate is not verified**.
- `MQTTClient(MQTT_CLIENT_ID, MQTT_SERVER, user=MQTT_USER, password=MQTT_PASS, ssl=ctx)`; no `port`, no `keepalive`.
- Last will on `<pub>/status`: `ESP32 board abruptly disconnected`, retained. On connect publishes `online` retained; `restart()` publishes `offline` retained before `machine.reset()`.
- Publishes use QoS 0.
- On `OSError` at connect or in the loop, `restart()` sleeps 10 s and resets the board, so an unreachable broker becomes an endless reboot loop.

### Topic contract (must stay compatible unless the owner agrees otherwise)

Published under `<pub>` = `MQTT_TOPIC_PUB`:

| Topic | Retained | Payload |
|---|---|---|
| `<pub>/dht11/temperature` | no | °C as text |
| `<pub>/dht11/humidity` | no | % as text |
| `<pub>/dht11/data-timestamp` | no | `YYYY-MM-DDTHH:MM:SSZ` (UTC) |
| `<pub>/status` | yes | `online`, `offline`, or the last will text |

Control: subscribed at `<MQTT_TOPIC_DEVICES_SUB>/control/#`. The command is read from the **payload** by substring match (`restart`, `blink`, `airsensor-read`, `change-loop-time`, `change-dht-read-time`); the subtopic is ignored.

### Known defects (from the code and the README's "Known limitations")

1. `change-loop-time` / `change-dht-read-time` call `int(msg)` on a payload that must also contain the command name, so they cannot work as designed.
2. `update_loop_time` sets the global `LOOP_TIME`, but the loop sleeps `config.LOOP_TIME`; both update functions print the old `config` value.
3. The payload arrives as `bytes` and is tested with `"restart" in msg` (a `str`); verify on the board whether this raises or silently never matches, and decode first.
4. `check_msg()` runs once per iteration, after which the loop blocks for the 5 s LED blink, the 15 s DHT wait and `LOOP_TIME`, so commands wait roughly 30 s.
5. No keepalive: a dead connection is only noticed when a publish fails.
6. Wi-Fi connect never times out; NTP failure raises in `boot.py`, leaving timestamps at year 2000.

### Broker-side state that a move can lose

Retained messages live on the broker: `<pub>/status` and any retained message under `<sub>/control/`. A new broker starts empty. Any dashboard, Node-RED flow, Home Assistant entity or phone app subscribed to the old broker stops receiving data until re-pointed (**OPEN-3**).

---

## 3. Feature 001: Broker migration

### Summary

Point the weather collector at a broker that keeps working after 2026-12-31, with **verified TLS**, the same topic contract and no credentials in the repository.

### Target broker

**Decided (owner, 2026-12-29): the same EMQX Cloud Serverless deployment the mulberry sensor (`watering-control-py`) already uses.** The self-hosted Hetzner broker and HiveMQ's Migration package are out of scope.

| Setting | Value |
|---|---|
| Host | `<EMQX_DEPLOYMENT_HOST>` (the same host as in the mulberry sensor's `config.py`; copy it from there or from the EMQX Cloud console) |
| Port | `8883` (MQTT over TLS) |
| TLS CA | DigiCert Global Root G2, the EMQX Cloud CA. Reuse the file from the reference project (`emqxsl-ca.der`, gitignored there) or download the CA from the EMQX Cloud console and convert it: `openssl x509 -in emqxsl-ca.crt -outform der -out emqxsl-ca.der`. Default `MQTT_CA_FILE = "broker-ca.der"` (changed from `emqxsl-ca.der` on 2026-12-30) |
| Auth | A **new** username/password for this board, created in the EMQX Cloud console (Access Control / Authentication). Do not reuse the mulberry sensor's credentials. Stored only in `config.py` as `<MQTT_USER>` / `<MQTT_PASS>` |
| Client id | `<MQTT_CLIENT_ID>`: must differ from the mulberry sensor's client id (`higrow-01` in its template), or the broker will disconnect one board whenever the other connects |
| Topics | Keep this board's current `MQTT_TOPIC_PUB` / `MQTT_TOPIC_DEVICES_SUB`. They do not overlap the mulberry sensor's `watering/...` base in the reference template; confirm against both real `config.py` files |

Notes for this broker:

- EMQX Cloud Serverless stops a deployment if no client connects for 30 days, and deletes it 30 days after that. Two boards connecting every few minutes keep it alive; mention this in the README.
- Check the deployment's connection and message limits in the EMQX console before adding a second device (manual step, not code).
- Owner's manual steps outside the repo: create the user in the EMQX console; copy the host and CA; publish any retained control messages on the new broker.

### User stories

1. As the owner, I want the weather collector to keep publishing after HiveMQ Cloud Serverless shuts down, so I don't lose temperature and humidity readings.
2. As the owner, I want the board to verify the broker's certificate, so it never sends credentials to an impostor.
3. As the owner, I want to switch broker host, port, credentials and CA by editing `config.py` and copying one CA file, without editing `main.py`.
4. As the owner, I want a clear way to confirm the board is really on the new broker.

### Functional requirements

- **FR-1** Verify the broker certificate: load the CA from a file (new key `MQTT_CA_FILE`, DER) and set `verify_mode = ssl.CERT_REQUIRED`. Never fall back to `CERT_NONE`. Model it on `connect_mqtt()` in `watering-control-py/main.py` (commit `0e60062` there).
- **FR-2** Hostname verification: make sure the TLS handshake sends SNI and checks the hostname for `MQTT_SERVER`; confirm that the `umqtt.simple` version used passes `server_hostname`, and pass it explicitly if not.
- **FR-3** Add `MQTT_PORT` to `config.py` (default 8883) and pass it to `MQTTClient`.
- **FR-4** Verification needs a correct clock: `boot.py` must sync NTP before MQTT connects, and if NTP fails the board retries rather than connecting with year-2000 time (see IMP-2).
- **FR-5** `deploy.sh` also uploads the CA file. `.gitignore` covers CA files (`*.der`, `*.crt`, `*.pem`) and `config.py`.
- **FR-6** Add `config.example.py` with every key and placeholder values (no real hosts or credentials), and update the README's configuration section and add a TLS note (how to get the CA for the chosen broker and convert PEM to DER).
- **FR-7** Topic contract unchanged: same `<pub>` topics, same retained flags, same control subscription.
- **FR-8** A short migration checklist in the README (or `docs/broker-migration.md`): back up `config.py` locally; create the user on the new broker (ACL limited to `<pub>/#` and `<sub>/control/#` if the broker supports ACLs); copy any retained control messages from HiveMQ before it shuts down (e.g. `mosquitto_sub -v -t '<sub>/control/#' --retained-only` or MQTTX); update `config.py`, deploy `config.py`, `main.py`, `boot.py` and the CA; watch the serial log and the new broker; re-point other subscribers (OPEN-3).

### Non-functional requirements

- **NFR-1** No secrets in git: no hosts, usernames, passwords or private keys in code, docs, tests or commit messages.
- **NFR-2** Works on the MicroPython build already on the board (**OPEN-4**).
- **NFR-3** If the broker is unreachable, the board must not reboot every 10 s forever (minimal fix here, full backoff in IMP-3).

### Acceptance criteria

- **AC-1** With `config.py` and the CA for the new broker, the serial log shows Wi-Fi, NTP, MQTT connect, and readings appear on `<pub>/dht11/temperature`, `/humidity` and `/data-timestamp` on the new broker.
- **AC-2** `<pub>/status` is `online` (retained) after connect, and the last will appears after pulling power.
- **AC-3** With a wrong CA file, the connection fails with a TLS error and no credentials are sent; the board does not connect unverified.
- **AC-4** A control message on the new broker (`blink`) is handled.
- **AC-5** `git grep` finds no broker hostnames, usernames or passwords.
- **AC-6** Done and deployed before 2026-12-31 23:59 (UTC-3).

---

## 4. Feature 002: Firmware improvements

Proposed from a read of the code, reusing what already works in `watering-control-py`. The owner chooses which to keep (**OPEN-2**). Ordered by value; each is independent.

### 4.1 Reliability

- **IMP-1 Bounded Wi-Fi connect.** Add `WIFI_TIMEOUT_S` and stop waiting after it, as `watering-control-py/boot.py` does; `main.py` checks `isconnected()` and retries later instead of crashing.
- **IMP-2 Safe NTP.** Wrap `ntptime.settime()`, retry a few times, allow `NTP_HOST` in config, and don't connect TLS while the clock is unset (year < 2024).
- **IMP-3 Reconnect with backoff instead of reboot loops.** On a connect or publish `OSError`, reconnect in place with growing delays (e.g. 5 s, 15 s, 60 s, capped), show the state on the LCD, and only `machine.reset()` after N failed attempts.
- **IMP-4 Keepalive and ping.** Set `keepalive=60` and call `ping()` (or `check_msg()`) often enough that the broker sees the client alive and the last will fires only on a real drop.
- **IMP-5 Watchdog.** `machine.WDT` with a timeout longer than one loop iteration, fed each iteration, so a hang resets the board.
- **IMP-6 DHT11 retry.** Retry the read up to 3 times, 1 s apart (DHT11 allows one read per second), instead of a fixed 15 s wait before a single attempt; publish nothing on failure (as today) and show the error on the LCD.

### 4.2 Control messages

- **IMP-7 Fix control parsing.** Decode the payload to `str` before matching. Move to the reference project's scheme: command in the subtopic, value in the payload (`<sub>/control/loop-time` = `30`, `<sub>/control/dht-wait` = `5`, `<sub>/control/restart`, `<sub>/control/blink`, `<sub>/control/read`). Keep the old payload-only commands working for one release if anything still sends them (**OPEN-5**).
- **IMP-8 Make timing changes take effect.** Loop uses the runtime `LOOP_TIME` / `DHT11_WAIT_TIME`, enforces sane minimums, and logs the new value.
- **IMP-9 Responsive loop.** Replace the blocking 5 s blink and long sleeps with a loop that calls `check_msg()` every ~100-500 ms and runs the reading on a timer (`time.ticks_ms()`), so commands are handled within a second.

### 4.3 Data and status

- **IMP-10 Consistent status values.** Last will payload `offline` (same word as a clean restart) instead of a sentence; publish readings with QoS 1. Changing the last will text affects subscribers (**OPEN-3**).
- **IMP-11 Timestamp validity.** Publish `data-timestamp` only when the clock is synced.
- **IMP-12 Device info.** Retained `<pub>/info` on connect: firmware version (constant or git short hash), MicroPython version, reset cause, Wi-Fi RSSI.
- **IMP-13 `TZ_OFFSET` into `config.py`.**

### 4.4 Project hygiene and tests

- **IMP-14 Host-testable helpers.** Move pure logic (timestamp formatting, control parsing and validation, backoff schedule) into a `calc.py`-style module with `unittest` tests runnable on the host (`python3 -m unittest discover -s tests`), as in the reference project.
- **IMP-15 Clean dependencies.** Replace `requirements.txt` with only the host tools actually used (`adafruit-ampy`, optionally `esptool`), drop the broken `certifi @ file:///...` line, and remove the empty `Pipfile` (or keep one tool, not both).
- **IMP-16 `umqtt.simple` install.** Document `import mip; mip.install("umqtt.simple")` on the board as the default, keeping the manual copy as a fallback; note the version.
- **IMP-17 Remove or move `readfile.py`** to a `tools/` folder with a comment, since it is a debug helper.
- **IMP-18 Config validation.** At start, check required `config.py` keys and print a clear error (and show it on the LCD) instead of failing later.

### Acceptance criteria (for the items kept)

- Each kept item has a host unit test where its logic is pure, and a step in a new README "Manual test checklist" where it needs the board.
- Topic contract from Section 2 unchanged unless an item explicitly changes it and the owner agreed.
- A command published on the control topic is handled within about 1 s (if IMP-9 is kept).
- With the broker down, the board keeps showing the last reading on the LCD, retries with backoff and recovers on its own when the broker is back (if IMP-3 is kept).

---

## 5. Reference: what to reuse from `watering-control-py`

| Topic | Where in the reference project |
|---|---|
| Verified TLS with a DER CA, `CERT_REQUIRED` | `main.py: connect_mqtt()`, README TLS note |
| Wi-Fi timeout, NTP with error handling | `boot.py` |
| `config.example.py` with documented keys; `getattr(config, KEY, default)` for optional keys | `config.example.py`, top of `main.py` |
| Pure helpers + host tests | `calc.py`, `tests/test_calc.py` |
| DHT11 settle and retry | `main.py: read_dht()` |
| Control by subtopic, value in payload, minimum bounds | `main.py: on_message()` |
| QoS 1 publishes, keepalive, `online` / `offline` status with last will | `main.py: send()`, `connect_mqtt()` |
| `mip` install of `umqtt.simple`, manual test checklist | `README.md` |

Do not copy the HiGrow-specific parts (deep sleep, soil/salt ADC, BH1750, GPIO4 power switching): this board is mains-powered with different pins.

---

## 6. Constraints

- MicroPython on ESP32. On-board code uses only modules available there (`machine`, `network`, `ssl`, `ntptime`, `dht`, `time`, `json`, `umqtt.simple`). No CPython-only libraries on the board.
- Pins are fixed: DHT11 GPIO17, LCD SoftI2C SDA 21 / SCL 22 at 0x27, LED GPIO2.
- The LCD is optional: every LCD call must keep working when `lcd is None`.
- Secrets only in `config.py` (gitignored). CA files gitignored; never commit private keys.
- Deploy with `ampy` via `deploy.sh`; serial settings in `.ampy`.
- No hardware CI: pure logic in host-tested modules, the rest in the README's manual checklist.
- Small, focused commits (one change per commit), merged by PR, as in the reference project.
- Leave the vendored `lcd/` driver unchanged.

---

## 7. Open questions for the owner

- **OPEN-1** ~~Target broker~~ Decided 2026-12-29: the EMQX Cloud deployment the mulberry sensor uses.
- **OPEN-2** Decided 2026-12-29: include all 18 improvements (IMP-1 to IMP-18), in spec order.
- **OPEN-3** Answered 2026-12-29: the only consumer is a Telegraf, InfluxDB and Grafana pipeline outside this project. Telegraf must be re-pointed to the EMQX broker (host, port 8883, CA, its own credentials) before 2026-12-31, or the Grafana data stops (owner's manual step, not code). It reads this board's topics, so the topic contract in Section 2 must not change. IMP-10 changes the `<pub>/status` payload: check whether Telegraf ingests that topic before shipping it.
- **OPEN-4** Answered 2026-12-29 (read over serial): MicroPython v1.23.0 (2024-06-02) on a generic ESP32. It supports `ssl.SSLContext` with `load_verify_locations` and `mip`. The local `umqtt/simple.py` already passes `server_hostname` and defaults to port 8883 with TLS; its upstream version is unknown and does not block the work.
- **OPEN-5** Decided 2026-12-29: nothing sends the old payload-only control commands, so IMP-7 replaces them outright (no legacy support).
- **OPEN-6** Answered 2026-12-29 (from the local `config.py`): `MQTT_CLIENT_ID = "ESP32_Weather_Collector"`, `MQTT_TOPIC_PUB = "sensors/air-sensors"`, `MQTT_TOPIC_DEVICES_SUB = "devices/air-sensors"`. These differ from the README examples, which should be updated. They do not overlap the mulberry sensor's topics.
