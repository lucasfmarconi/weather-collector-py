# Quickstart: verify the broker migration

Run these on the bench before relying on the board. Section references are to [spec.md](./spec.md); settings to [contracts/config.md](./contracts/config.md).

## Prerequisites

- EMQX Cloud console: a new user for this board, a client id different from the mulberry sensor's, and the deployment host.
- The broker's CA as a `.der` file in the project root, named as `MQTT_CA_FILE` says (default `broker-ca.der`). Copy it from `watering-control-py` or convert the console download.
- `config.py` filled in from `config.example.py` (new host, port 8883, new credentials, `MQTT_CA_FILE`).
- A way to see the new broker: MQTTX, or `mosquitto_sub` with the CA (`--cafile` takes PEM/CRT) subscribed to `sensors/air-sensors/#` with the board's or an admin user.
- Serial monitor on the board (`screen /dev/cu.usbserial-0001 115200`; close it before running `ampy`).

## 0. Host tests

```bash
python3 -m unittest discover -s tests
```

Expect all tests in `tests/test_calc.py` to pass (retry schedule and clock check).

## 1. Deploy

```bash
./deploy.sh
```

Expect `config.py`, `boot.py`, `main.py`, `calc.py`, the `lcd/` files and the `.der` file in the output.

## 2. Happy path (AC-1, AC-2, SC-002)

1. Reset the board and watch the serial log: Wi-Fi, `Time synced`, MQTT connect.
2. On the new broker, readings appear on `sensors/air-sensors/dht11/temperature`, `/humidity` and `/data-timestamp` within 60 s.
3. `sensors/air-sensors/status` shows `online` (retained: a fresh subscriber sees it immediately).

## 3. Last will (AC-2)

Keep a subscription open on `sensors/air-sensors/status`, then pull the board's power. The broker drops the silent client after about 90 s (1.5 x the 60 s keepalive) and the status topic changes to `ESP32 board abruptly disconnected` (retained). Wait up to 2 minutes. Without a keepalive the will would never be published, because the broker would not notice the dead connection.

## 4. Control message (AC-4, SC-006)

Publish payload `blink` on `devices/air-sensors/control/test`. The LED turns on for about 5 s.

## 5. Wrong CA (AC-3, SC-003)

1. Temporarily point `MQTT_CA_FILE` at a different valid DER certificate (not the EMQX root), deploy `config.py`, reset.
2. Expect a certificate verification error on serial, a retry message on the LCD, and no new client on the broker.
3. In the EMQX console, confirm the board's user never appears as connected.
4. Restore the right CA setting and redeploy.

## 6. Wrong hostname (FR-002)

Set `MQTT_SERVER` to a different name that resolves to the same broker (or its IP address), redeploy. Expect the handshake to fail. Restore afterwards. If the connection succeeds, stop: hostname checking is not active and the plan's decision R2 must be revisited.

## 7. Missing CA file

Remove the `.der` file from the board (`ampy rm <your CA file name>`), reset. Expect a clear "CA file" error and retries, with no unverified connection. Redeploy the file.

## 8. Unreachable broker (SC-005)

Set `MQTT_SERVER` to an unreachable host and deploy. Over 10 minutes the board stays up (no repeated resets), retries at 5, 15, 60, 120, 300 s, and shows the state on the LCD. Restore the host; the board connects on the next retry without a manual reset.

## 9. Clock gate

Hard to force on hardware. Check by reading the code path: with the year below 2024 the board resyncs and does not attempt TLS. Optionally block UDP port 123 on the bench network and confirm the board waits instead of showing a certificate error.

## 10. No secrets in git (AC-5, SC-004)

```bash
git grep -n -i -E "[a-z0-9-]+\.(emqxsl\.com|hivemq\.cloud)|(MQTT_USER|MQTT_PASS) *= *['\"][^<]" -- . ':!weather-collector-spec.md' ':!specs'
git status --short   # config.py and *.der must not be listed
```

Expect no real hostnames, usernames or passwords in tracked files.

## 11. Cut-over (owner, before 2026-12-31 23:59 UTC-3)

1. Copy retained control messages from HiveMQ (e.g. `mosquitto_sub -v -t 'devices/air-sensors/control/#' --retained-only`) and republish on EMQX if any.
2. Re-point Telegraf to EMQX (host, port 8883, CA, its own credentials).
3. Confirm new points in InfluxDB and the Grafana dashboard (SC-007).
