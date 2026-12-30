# Weather Collector

MicroPython firmware for an ESP32 that collects temperature and humidity with a DHT11 sensor and publishes the readings to an MQTT broker over TLS. It shows the latest reading on a 16×2 I2C LCD and listens for control messages to restart the board, blink the LED, force a reading, or change timing parameters.

## Requirements

- ESP32 microcontroller running MicroPython
- DHT11 sensor
- 16×2 HD44780 LCD with a PCF8574 I2C backpack (optional — the firmware keeps running if it is missing)
- MQTT broker (TLS)
- Wi-Fi network

## Project layout

| Path | Role |
|------|------|
| `boot.py` | Runs on every boot: connects to Wi-Fi and syncs the clock via NTP |
| `main.py` | Application: LCD, DHT11, MQTT publish/subscribe, main loop |
| `calc.py` | Pure helpers (MQTT retry delays, clock check) with host unit tests |
| `tests/` | `unittest` tests for `calc.py` (run on the computer, not the board) |
| `config.example.py` | Template for `config.py` with every key and placeholder values |
| `config.py` | Wi-Fi/MQTT credentials and timings (git-ignored, copy it from `config.example.py`) |
| `*.der` | CA certificate used to verify the broker (git-ignored, see [TLS](#tls-and-the-ca-file)) |
| `lcd/` | Vendored HD44780/I2C driver ([dhylands/python_lcd](https://github.com/dhylands/python_lcd)) |
| `umqtt/simple.py` | MQTT client library (git-ignored, copy it from MicroPython's `umqtt.simple`) |
| `deploy.sh` | Uploads the files to the board with `ampy` |
| `.ampy` | Serial port settings used by `ampy` |

## Configuration

Copy `config.example.py` to `config.py` in the project root (it is git-ignored) and fill in your Wi-Fi and MQTT broker details. All keys:

| Key | Description |
|-----|-------------|
| `WIFI_SSID`, `WIFI_PASSWORD` | Wi-Fi credentials |
| `MQTT_SERVER` | Broker hostname; the certificate is checked against this name |
| `MQTT_PORT` | Optional, default `8883` (MQTT over TLS) |
| `MQTT_USER`, `MQTT_PASS` | Credentials for this board, not shared with other devices |
| `MQTT_CLIENT_ID` | Must be unique on the broker, or two clients keep disconnecting each other |
| `MQTT_CA_FILE` | Optional, default `broker-ca.der`; CA certificate file on the board ([TLS](#tls-and-the-ca-file)) |
| `MQTT_TOPIC_PUB` | Base topic for published data and status (e.g. `sensors/air-sensors`) |
| `MQTT_TOPIC_DEVICES_SUB` | Base topic for control (e.g. `devices/air-sensors`); the board subscribes to `<MQTT_TOPIC_DEVICES_SUB>/control/#` |
| `LOOP_TIME` | Seconds to sleep at the end of each main-loop iteration |
| `DHT11_WAIT_TIME` | Seconds to wait before each DHT11 measurement |

The local timezone used for the LCD clock is set by `TZ_OFFSET` in `main.py` (default UTC-3).

## TLS and the CA file

The board verifies the broker's certificate and never connects without doing so. If the CA file is missing, wrong, or the clock is not set yet, the board does not connect: it shows the reason on the serial log and the LCD and retries (see [Connection retries](#connection-retries)). Credentials are only sent after the certificate check succeeds.

1. Get the CA certificate for your broker. For EMQX Cloud, download it from the deployment's overview page in the EMQX Cloud console (it is DigiCert Global Root G2).
2. The board needs it in DER format. If you have PEM/CRT, convert it:
   ```sh
   openssl x509 -in ca.crt -outform der -out broker-ca.der
   ```
3. Put the `.der` file in the project root and set `MQTT_CA_FILE` to its name (default `broker-ca.der`; any other name works if you set it in `config.py`). `./deploy.sh` uploads every `*.der` in the project root. CA files (`*.der`, `*.crt`, `*.pem`) are git-ignored.

> **EMQX Cloud Serverless idle rule:** a deployment with no client connected for 30 days is stopped, and deleted 30 days after that. A board that connects regularly keeps it alive.

## Connection retries

When the broker cannot be reached (or the certificate check fails), the board keeps running and retries after 5, 15, 60, 120 and then every 300 seconds, instead of rebooting. It connects again by itself once the broker is back. The board only resets itself for the `restart` control command.

The connection uses a 60 s keepalive, and the main loop pings the broker at least every 30 s. If the board loses power, the broker notices after about 90 s and publishes the last-will message on `<MQTT_TOPIC_PUB>/status`.

## Usage

1. Wire the sensor, LCD and LED as described in [Wiring / Pinout](#wiring--pinout).
2. Create `config.py` as described above.
3. Set up the host tooling and deploy:
   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt

   ./deploy.sh              # upload everything
   ./deploy.sh main.py      # or upload a single file
   ```
   `deploy.sh` uploads `config.py`, `boot.py`, `main.py`, `calc.py`, the `lcd/` driver (creating `lcd/` on the board if needed) and the `*.der` CA file. `umqtt/simple.py` is not uploaded by the script; put it on the board once with:
   ```sh
   ampy mkdir umqtt
   ampy put umqtt/simple.py umqtt/simple.py
   ```
4. The board connects to Wi-Fi, syncs the time over NTP, connects to the MQTT broker and starts publishing.
5. Control the board by publishing messages to the control topic.

## MQTT topics

With `MQTT_TOPIC_PUB` as the base topic, the board publishes:

| Topic | Payload |
|-------|---------|
| `<base>/dht11/temperature` | Temperature in °C |
| `<base>/dht11/humidity` | Relative humidity in % |
| `<base>/dht11/data-timestamp` | UTC time of the reading, ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`) |
| `<base>/status` | `online` on connect, `offline` on a clean restart (retained). If the board drops unexpectedly, the broker publishes the last-will message `ESP32 board abruptly disconnected`. |

## MQTT Control Messages

The board subscribes to `<MQTT_TOPIC_DEVICES_SUB>/control/#`. The command is read from the message **payload**; the subtopic is not used.

- `restart`: Restarts the ESP32 (publishes `offline` first).
- `blink`: Blinks the onboard LED.
- `airsensor-read`: Reads the DHT11 sensor and publishes the data.
- `change-loop-time`: Changes the loop time interval.
- `change-dht-read-time`: Changes the DHT11 sensor read time interval.

> **Note:** messages are only processed when the main loop calls `check_msg()`, once per iteration. Each iteration includes the LED blink (5 s), the DHT11 wait and `LOOP_TIME`, so expect a delay before a command is handled.

### Known limitations

- `change-loop-time` and `change-dht-read-time` convert the payload straight to an integer, so the payload cannot both name the command and carry the value yet.
- `change-loop-time` updates the in-memory `LOOP_TIME`, but the main loop still sleeps for `config.LOOP_TIME`.

## Migrating to a new broker

Everything broker-specific lives in `config.py` and the CA file, so moving to another broker needs no code change. The topics stay the same, so subscribers (for example Telegraf) keep reading the same topics once they point to the new broker.

1. Back up your current `config.py` somewhere outside the repository.
2. On the new broker, create a user for this board only, and limit it with an ACL if the broker supports it: publish on `<MQTT_TOPIC_PUB>/#`, subscribe on `<MQTT_TOPIC_DEVICES_SUB>/control/#`. Pick a client id that no other device uses.
3. Before the old broker shuts down, copy any retained control messages, for example `mosquitto_sub -v -t '<MQTT_TOPIC_DEVICES_SUB>/control/#' --retained-only`, and republish them on the new broker. Retained messages are not migrated automatically; `<MQTT_TOPIC_PUB>/status` is republished by the board on connect.
4. Get the new broker's CA as a `.der` file ([TLS](#tls-and-the-ca-file)) and update `config.py` (`MQTT_SERVER`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASS`, `MQTT_CLIENT_ID`, `MQTT_CA_FILE`).
5. Run `./deploy.sh`, then watch the serial log and the new broker's topics until readings arrive.
6. Point every other subscriber (Telegraf, dashboards, apps) to the new broker with its own credentials and the CA.

## Testing

The board cannot be run in CI. Pure helpers in `calc.py` have host tests:

```sh
python3 -m unittest discover -s tests
```

Everything that needs the board is checked by hand: follow the steps in [`specs/001-broker-migration/quickstart.md`](specs/001-broker-migration/quickstart.md) (happy path, last will, control message, wrong CA, wrong hostname, missing CA file, unreachable broker).

## Wiring / Pinout

### DHT11 Sensor → ESP32

| DHT11 Pin | ESP32 Pin  | Notes          |
|-----------|------------|----------------|
| VCC       | 3.3V       | Power          |
| GND       | GND        | Ground         |
| DATA      | GPIO 17    | Digital signal |

### I2C LCD (16×2) → ESP32

| LCD Pin | ESP32 Pin | Notes                          |
|---------|-----------|--------------------------------|
| VCC     | 5V        | Power                          |
| GND     | GND       | Ground                         |
| SDA     | GPIO 21   | I2C data (SoftI2C)             |
| SCL     | GPIO 22   | I2C clock (SoftI2C)            |

> **LCD I2C address:** `0x27`

### Onboard LED

| Function    | ESP32 Pin |
|-------------|-----------|
| Status LED  | GPIO 2    |

---

## Extra
### Working with ESP32 board and MicroPython
* Working with a Serial board connected
  * Follow serial output: `screen /dev/tty.usbserial-0001 115200`
  * Kill a dangling `screen` process: `screen -ls`, then `screen -XS PROCESS_NUM quit`

### Using ampy commands

[Ampy](https://github.com/scientific-python/adafruit-ampy) is a tool to interact with a MicroPython board over a serial connection. The serial port, baud rate and delay are read from the `.ampy` file in the project root (`AMPY_PORT`, `AMPY_BAUD`, `AMPY_DELAY`). On macOS, if you get "Could not enter raw repl", try `AMPY_DELAY=2.0` and lower from there. Pass `--port` to override the port. Some useful commands:

- **List files on the board:**
  ```sh
  ampy ls
  ```

- **Upload a file to the board:**
  ```sh
  ampy put main.py
  ```

- **Download a file from the board:**
  ```sh
  ampy get boot.py
  ```

- **Run a script on the board:**
  ```sh
  ampy run main.py
  ```

- **Remove a file from the board:**
  ```sh
  ampy rm main.py
  ```

## License

This project is licensed under the MIT License.
