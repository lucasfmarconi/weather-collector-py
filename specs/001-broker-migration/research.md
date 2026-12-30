# Research: Broker Migration

All technical unknowns were resolved before planning; nothing is marked NEEDS CLARIFICATION.

## R1 — Verifying the broker certificate on MicroPython v1.23.0

- **Decision**: `ssl.SSLContext(PROTOCOL_TLS_CLIENT)`, read the DER CA file in binary mode, `ctx.load_verify_locations(cadata=<bytes>)`, `ctx.verify_mode = ssl.CERT_REQUIRED`.
- **Rationale**: this exact pattern already runs on the mulberry sensor against the same EMQX deployment (`connect_mqtt()` in `watering-control-py`, commit `0e60062`). Reading the file and passing `cadata` avoids relying on `cafile` path handling. A DigiCert root DER is about 1.5 KB, which is trivial for ESP32 RAM.
- **Alternatives considered**: `cafile=` path (less proven on this build); embedding the CA bytes in `config.py` (works, but mixes a certificate into the secrets file and makes rotation less obvious); keeping `CERT_NONE` (rejected: it is the exact weakness this feature closes).

## R2 — Hostname checking

- **Decision**: rely on `umqtt.simple`, whose `connect()` calls `ssl.wrap_socket(sock, server_hostname=self.server)`. With `CERT_REQUIRED`, mbedTLS validates the chain and the certificate's name against that hostname.
- **Rationale**: the local copy of `umqtt/simple.py` already does this, so no library change is needed (it stays gitignored).
- **Verification**: quickstart step "wrong host" checks that pointing `MQTT_SERVER` at a different name that resolves to the same broker fails the handshake.
- **Alternatives considered**: patching `umqtt/simple.py` (rejected: the file is gitignored and copied by hand, so a patch would not travel with the repo).

## R3 — Why credentials are never sent on a failed verification

- **Decision**: no extra code needed.
- **Rationale**: the TLS handshake finishes (or fails) inside `wrap_socket`, before `umqtt.simple` builds and sends the MQTT CONNECT packet that carries the username and password.

## R4 — Clock requirement

- **Decision**: treat the clock as set when `calc.clock_is_set(time.gmtime()[0])` is true (year >= 2024); otherwise retry `ntptime.settime()` before connecting. `boot.py` wraps `settime()` in `try/except` with a few retries instead of letting it raise.
- **Rationale**: certificate validity dates are checked during the handshake; an unset clock (year 2000) would make verification fail with a confusing error. The check also protects reconnects.
- **Alternatives considered**: blocking forever in `boot.py` (rejected: it would stall access to the REPL and hide the cause); skipping date checks (not possible with `CERT_REQUIRED`).

## R5 — Reconnect behaviour

- **Decision**: in-place reconnect loop with delays 5, 15, 60, 120, 300 s (last value repeats), from `calc.retry_delay(attempt)`. `machine.reset()` is no longer used for connection errors.
- **Rationale**: removes the 10 s reboot loop (NFR-3 / FR-011), keeps the LCD showing the last reading, and recovers by itself. This is the minimum needed now; a watchdog and a reset-after-N policy are IMP-3 and IMP-5 in feature 002. The 60 s keepalive was pulled forward from IMP-4: with `keepalive=0` (the `umqtt.simple` default) the broker never times out a board that lost power, so the last will is never published (found on the bench, 2026-12-30). The broker drops a silent client after about 1.5 x the keepalive, and the loop pings at least every 30 s.
- **Alternatives considered**: only lengthening the sleep before `machine.reset()` (rejected: still reboots, loses LCD state, and reboot plus NTP plus TLS is heavier than a retry); full IMP-3 now (rejected: scope creep against a 2-day deadline).

## R6 — Config keys and defaults

- **Decision**: add `MQTT_PORT` (default 8883) and `MQTT_CA_FILE` (default `broker-ca.der`), read with `getattr` defaults; keep every existing key name.
- **Rationale**: an old `config.py` keeps working, and renaming keys (the reference project uses `MQTT_BROKER` / `MQTT_PASSWORD`) would only add churn.

## R7 — Getting the CA onto the board

- **Decision**: reuse the DER file from the reference project (`watering-control-py/emqxsl-ca.der`), or download the CA from the EMQX Cloud console and convert it (`openssl x509 -in emqxsl-ca.crt -outform der -out emqxsl-ca.der`). `deploy.sh` uploads any `*.der` in the project root; `.gitignore` ignores `*.der`, `*.crt`, `*.pem`.
- **Rationale**: the same deployment means the same CA (DigiCert Global Root G2). A root certificate is public, but the spec treats CA files as ignored by git for consistency with the reference project.

## R8 — Testing approach

- **Decision**: pure logic in `calc.py` (`retry_delay`, `clock_is_set`) with `unittest` tests run on the host; everything that needs the board is a manual step in `quickstart.md`.
- **Rationale**: no hardware CI exists, and constitution principle V requires host tests for pure logic. `main.py` runs a whole cycle on import and cannot be imported off the board, so the logic moves out of it. Same pattern as `watering-control-py`.
- **Alternatives considered**: keeping the schedule inline in `main.py` with a Complexity Tracking exception (rejected: it breaks principle V on the day it is ratified); waiting for feature 002's wider helper module (rejected: delays compliance for no gain).

## R9 — Cut-over sequencing and the Telegraf pipeline

- **Decision**: leave HiveMQ untouched until the board is verified on EMQX, then re-point Telegraf. Both steps are the owner's manual work.
- **Rationale**: HiveMQ shuts down after 2026-12-31 with data deleted in early January 2027, so a rollback path exists until the deadline. Telegraf reads this board's topics, which is why the topic contract must not change.
- **Risk**: EMQX Serverless stops a deployment after 30 days with no client connection; two boards connecting regularly prevent this. Documented in the README.

## R10 — Status last will

- **Decision**: unchanged (`ESP32 board abruptly disconnected`, retained).
- **Rationale**: Telegraf may ingest `<pub>/status`; changing the text (IMP-10) is deferred to feature 002 so it can be checked against the pipeline first.
