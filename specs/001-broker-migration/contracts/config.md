# Contract: `config.py` and the CA file

`config.py` is gitignored and uploaded by `deploy.sh`. `config.example.py` (new, committed) lists every key below with placeholder values only.

## Keys

| Key | Required | Default | Meaning |
|---|---|---|---|
| `WIFI_SSID`, `WIFI_PASSWORD` | yes | | Wi-Fi credentials |
| `MQTT_SERVER` | yes | | broker hostname (certificate is checked against it) |
| `MQTT_PORT` | no | `8883` | MQTT over TLS |
| `MQTT_USER`, `MQTT_PASS` | yes | | this board's broker credentials |
| `MQTT_CLIENT_ID` | yes | | unique per client |
| `MQTT_CA_FILE` | no | `emqxsl-ca.der` | DER CA file name on the board |
| `MQTT_TOPIC_PUB` | yes | | base topic for published data and status |
| `MQTT_TOPIC_DEVICES_SUB` | yes | | base topic for control |
| `LOOP_TIME`, `DHT11_WAIT_TIME` | yes | | seconds, as today |

## CA file

- Format: DER. If you have PEM/CRT: `openssl x509 -in <ca>.crt -outform der -out <ca>.der`.
- Source for EMQX Cloud: the CA download in the EMQX Cloud console, or the existing `emqxsl-ca.der` from `watering-control-py`.
- Must be on the board at the path named by `MQTT_CA_FILE` (root of the filesystem, next to `main.py`).
- Must not be committed (`*.der`, `*.crt`, `*.pem` are ignored).

## Behaviour contract

- Missing or unreadable CA file: error shown on serial and LCD, retry later, no connection.
- Wrong CA, wrong hostname or expired certificate: handshake fails, no credentials sent, retry later.
- The board never connects without verifying the certificate.
