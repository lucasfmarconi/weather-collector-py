# Implementation Plan: Broker Migration

**Branch**: `001-broker-migration` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

## Summary

Move the weather collector from HiveMQ Cloud Serverless (shuts down 2026-12-31) to the EMQX Cloud Serverless deployment the mulberry sensor already uses. The board verifies the broker certificate against a DER CA file with `CERT_REQUIRED` (modelled on `connect_mqtt()` in `watering-control-py`), gets its port and CA file name from `config.py`, only connects once the clock is set, and retries a failed connection in place with growing delays instead of rebooting every 10 s. The topic contract is untouched. Broker, host, credentials and CA are pure configuration, documented in a new `config.example.py` and a README migration checklist.

## Technical Context

**Language/Version**: MicroPython v1.23.0 (2024-06-02) on a generic ESP32 (read from the board on 2026-12-29)

**Primary Dependencies**: on-board `umqtt.simple` (local copy already passes `server_hostname` and defaults to port 8883 with TLS), `ssl`, `ntptime`, `machine`, `dht`, vendored `lcd/` driver (unchanged). Host: `ampy` for deploy, `openssl` to convert the CA PEM to DER.

**Storage**: files on the board's flash (`config.py`, CA `.der` file). No database.

**Testing**: `unittest` on the host for pure logic (`python3 -m unittest discover -s tests`), manual on the board for everything else, per [quickstart.md](./quickstart.md).

**Target Platform**: ESP32, mains-powered, continuous loop (no deep sleep).

**Project Type**: embedded firmware (single flat project, deployed file by file).

**Performance Goals**: first reading on the new broker within 60 s of power-on (SC-002); recovery within one retry interval after the broker returns (SC-005).

**Constraints**: only modules available on MicroPython; pins fixed (DHT11 GPIO17, LCD SDA 21 / SCL 22 at 0x27, LED GPIO2); LCD optional (`lcd is None` must keep working); no secrets, hosts or CA files in git; vendored `lcd/` untouched; topic contract unchanged; deployed before 2026-12-31 23:59 UTC-3.

**Scale/Scope**: one board, one broker, one subscriber pipeline (Telegraf → InfluxDB → Grafana, out of repo). Touches `main.py`, `boot.py`, `deploy.sh`, `.gitignore`, `README.md`; adds `config.example.py`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against `.specify/memory/constitution.md` v1.0.0 (ratified 2026-12-30).

| Principle / constraint | Status |
|---|---|
| I. MicroPython-only on-board code | Pass: `ssl`, `ntptime`, `time`, `machine`, `umqtt.simple` only; `calc.py` is plain Python with no imports |
| II. Secrets never enter git | Pass: `.gitignore` gains `*.der`, `*.crt`, `*.pem`; `config.example.py` has placeholders only |
| III. Verified TLS, always | Pass: `CERT_REQUIRED` only, no fallback; clock gate before every connect |
| IV. Stable topic contract | Pass: topics, retained flags, payloads and last-will text unchanged |
| V. Test where possible, checklist where not | Pass: retry schedule and clock check live in `calc.py` with host tests; board behaviour is in `quickstart.md` |
| Fixed pins, LCD optional, `lcd/` unchanged | Pass: new status messages go through the existing guarded LCD helpers |
| Deploy via `ampy` / `deploy.sh` | Pass: `deploy.sh` uploads the CA file and `calc.py` |
| Small focused commits, PR merge | Applies at implementation time (see tasks) |

**Post-design re-check**: still passes; no complexity violations (see below).

## Project Structure

### Documentation (this feature)

```text
specs/001-broker-migration/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── mqtt-topics.md   # Topic contract (unchanged) other systems rely on
│   └── config.md        # config.py keys and the CA file
└── tasks.md             # Phase 2 output (/speckit-tasks, not created here)
```

### Source Code (repository root)

```text
boot.py                # MODIFY: NTP with error handling and a few retries (no crash)
main.py                # MODIFY: verified TLS, port/CA from config, clock gate, in-place reconnect
calc.py                # NEW: pure helpers (retry_delay, clock_is_set), host-testable
tests/test_calc.py     # NEW: unittest for calc.py
deploy.sh              # MODIFY: upload the CA .der file and calc.py
.gitignore             # MODIFY: ignore *.der, *.crt, *.pem, __pycache__/
config.example.py      # NEW: every key with placeholder values
README.md              # MODIFY: config table, TLS note, 30-day idle rule, migration checklist, fix topic examples
lcd/                   # unchanged (vendored)
```

**Structure Decision**: keep the existing flat firmware layout. One small new module, `calc.py`, holds only the pure logic this feature adds (retry delays, clock check) so it can be tested on the host, as in `watering-control-py`. `main.py` keeps all MQTT and hardware code. Moving other pure logic (timestamp formatting, control parsing) into `calc.py` is feature 002 (IMP-14).

## Design Decisions

1. **Verified TLS** (FR-001, FR-002): build the `SSLContext`, read the DER file and pass it with `load_verify_locations(cadata=...)`, then set `verify_mode = ssl.CERT_REQUIRED`. No `CERT_NONE` path exists in the code. `umqtt.simple` wraps the socket with `server_hostname=self.server`, so the hostname is checked during the handshake. The handshake happens before the MQTT CONNECT packet, so a failed verification means credentials are never sent (SC-003).
2. **Config** (FR-003, FR-006): `MQTT_PORT` (default 8883) and `MQTT_CA_FILE` (default `broker-ca.der`) are read with `getattr(config, KEY, default)`, as the reference project does for optional keys. Existing keys (`MQTT_SERVER`, `MQTT_USER`, `MQTT_PASS`, ...) keep their names.
3. **Clock gate** (FR-004): `boot.py` tries NTP a few times without crashing. Before every connect attempt `main.py` checks `calc.clock_is_set(time.gmtime()[0])` (year at least 2024) and retries the sync if not, so reconnects after a long outage are also covered.
4. **Reconnect pacing** (FR-011): connect failures and publish `OSError`s trigger an in-place reconnect with delays growing 5, 15, 60, 120, then 300 s (capped), showing the state on the LCD and serial. The board no longer calls `machine.reset()` for connection problems; resets stay only for the explicit `restart` command. The schedule is `calc.retry_delay(attempt)`. The connection also uses a 60 s keepalive, and the main loop pings the broker at least every 30 s: without it the broker never notices a board that lost power, so the last will (AC-2) would not be published. Full backoff and the watchdog remain in feature 002.
5. **Missing or wrong-format CA**: a clear serial/LCD message, then the same retry path. Never an unverified fallback.
6. **Topic contract and last will** (FR-008): untouched, including the last-will text, QoS 0 publishes and retained flags.
7. **Cut-over order** (owner steps, FR-009): create EMQX user → copy retained control messages from HiveMQ → deploy and verify on the board → re-point Telegraf. HiveMQ stays untouched until the new path is verified.

## Complexity Tracking

No constitution violations to justify.
