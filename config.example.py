# Copy this file to config.py and fill in your values. config.py is git-ignored.

# Wi-Fi
WIFI_SSID = "<your-wifi-ssid>"
WIFI_PASSWORD = "<your-wifi-password>"

# MQTT broker (TLS). The certificate is verified against MQTT_CA_FILE.
MQTT_SERVER = "<broker-hostname>"
MQTT_PORT = 8883  # optional, default 8883
MQTT_USER = "<mqtt-user-for-this-board>"
MQTT_PASS = "<mqtt-password-for-this-board>"
MQTT_CLIENT_ID = "<unique-client-id>"  # must differ from every other client on the broker
MQTT_CA_FILE = "emqxsl-ca.der"  # optional, DER file uploaded next to main.py

# Topics
MQTT_TOPIC_PUB = "<base-topic-for-readings-and-status>"  # e.g. sensors/air-sensors
MQTT_TOPIC_DEVICES_SUB = "<base-topic-for-control>"  # e.g. devices/air-sensors

# Timing, in seconds
LOOP_TIME = 10
DHT11_WAIT_TIME = 15
