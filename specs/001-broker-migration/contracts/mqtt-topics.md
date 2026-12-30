# Contract: MQTT topics (unchanged by this feature)

Telegraf, and any other subscriber, depends on this. The migration changes the broker only; nothing below changes. Values are the ones currently in the board's `config.py`; `<pub>` = `sensors/air-sensors`, `<sub>` = `devices/air-sensors`.

## Published by the board

| Topic | Retained | QoS | Payload |
|---|---|---|---|
| `<pub>/dht11/temperature` | no | 0 | degrees Celsius as text, e.g. `24` |
| `<pub>/dht11/humidity` | no | 0 | percent as text, e.g. `61` |
| `<pub>/dht11/data-timestamp` | no | 0 | `YYYY-MM-DDTHH:MM:SSZ` (UTC) |
| `<pub>/status` | yes | 0 | `online`, `offline`, or the last-will text `ESP32 board abruptly disconnected` |

## Subscribed by the board

| Topic filter | Behaviour |
|---|---|
| `<sub>/control/#` | the command is read from the payload by substring: `restart`, `blink`, `airsensor-read`, `change-loop-time`, `change-dht-read-time`. The subtopic is ignored. (Known defects in the timing commands are feature 002.) |

## Broker-side requirements

- A user for this board only, with an ACL limited to publish on `<pub>/#` and subscribe on `<sub>/control/#` where the broker supports it.
- A client id different from any other client's.
- Retained messages are not migrated automatically: copy any retained message under `<sub>/control/` from the old broker before it shuts down. `<pub>/status` is republished by the board on connect.
