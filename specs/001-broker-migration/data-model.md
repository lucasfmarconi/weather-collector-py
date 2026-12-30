# Data Model: Broker Migration

There is no database. The "data" is the board's configuration, the CA file, the MQTT topic contract and the connection lifecycle.

## Broker connection settings (`config.py`, gitignored)

| Key | Type | Required | Default | Notes |
|---|---|---|---|---|
| `WIFI_SSID` | str | yes | | existing |
| `WIFI_PASSWORD` | str | yes | | existing |
| `MQTT_SERVER` | str | yes | | broker hostname; also the name the certificate is checked against |
| `MQTT_PORT` | int | no | `8883` | **new** |
| `MQTT_USER` | str | yes | | dedicated to this board, not shared with the mulberry sensor |
| `MQTT_PASS` | str | yes | | existing |
| `MQTT_CLIENT_ID` | str | yes | | must differ from every other client on the broker (currently `ESP32_Weather_Collector`) |
| `MQTT_CA_FILE` | str | no | `emqxsl-ca.der` | **new**; DER file on the board's flash |
| `MQTT_TOPIC_PUB` | str | yes | | base for published topics (currently `sensors/air-sensors`) |
| `MQTT_TOPIC_DEVICES_SUB` | str | yes | | base for control (currently `devices/air-sensors`) |
| `LOOP_TIME` | int (s) | yes | | existing, unchanged |
| `DHT11_WAIT_TIME` | int (s) | yes | | existing, unchanged |

Validation: at connect time the CA file must exist and be readable. Anything else invalid surfaces as a connection error handled by the retry loop. A full key-presence check is IMP-18 in feature 002.

## CA file

- DER-encoded trusted root for the broker (DigiCert Global Root G2 for EMQX Cloud).
- Lives next to the code on the board, listed in `.gitignore`, uploaded by `deploy.sh`.

## Topic contract (unchanged)

See [contracts/mqtt-topics.md](./contracts/mqtt-topics.md).

## Connection lifecycle

```text
boot.py:  WIFI_CONNECTING -> NTP_SYNC (best effort, a few tries)
main.py:  CLOCK_CHECK -> TLS_CONNECT -> ONLINE
          ONLINE --publish/check_msg OSError--> RETRY_WAIT
          CLOCK_CHECK/TLS_CONNECT --failure--> RETRY_WAIT
          RETRY_WAIT --delay elapsed--> CLOCK_CHECK
```

| State | Entered when | Leaves when | Board shows |
|---|---|---|---|
| `CLOCK_CHECK` | start, or after a retry delay | year >= 2024 (else resync, then `RETRY_WAIT` on failure) | LCD: "Syncing clock..." |
| `TLS_CONNECT` | clock is set | CA loaded, handshake verified, MQTT CONNECT accepted -> `ONLINE`; any error -> `RETRY_WAIT` | LCD: "Connecting to MQTT..." |
| `ONLINE` | broker accepted the connection | `OSError` on publish or `check_msg` | normal readings; status `online` (retained) |
| `RETRY_WAIT` | any failure above | delay elapsed | LCD: failure reason and next retry |

Retry delays (`calc.retry_delay`): 5, 15, 60, 120, 300 s, then 300 s repeating; the attempt counter resets on a successful connect. `machine.reset()` happens only for the `restart` control command.

## Board status values (unchanged)

| Value | Published by | Retained |
|---|---|---|
| `online` | board, after connect | yes |
| `offline` | board, on the `restart` command | yes |
| `ESP32 board abruptly disconnected` | broker (last will) | yes |
