# Feature Specification: Broker Migration

**Feature Branch**: `001-broker-migration`

**Created**: 2026-12-29

**Status**: Draft

**Input**: User description: "for 001-broker-migration" (scope: Section 3 of `weather-collector-spec.md`, with Sections 1, 2, 5 and 6 as shared context)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Readings keep flowing after the old broker shuts down (Priority: P1)

The owner moves the weather collector from the retiring HiveMQ Cloud Serverless service to the EMQX Cloud deployment already used by the mulberry sensor. After the move, temperature, humidity and timestamp readings and the online/offline status appear on the new broker under the same topics as before, so the existing Telegraf, InfluxDB and Grafana pipeline can be re-pointed without changes to what it reads.

**Why this priority**: HiveMQ stops accepting connections after 2026-12-31 and deletes data in early January 2027. Without this, all readings stop.

**Independent Test**: Deploy the board with settings for the new broker, watch the serial log, and subscribe to `sensors/air-sensors/#` on the new broker. Readings and a retained `online` status appear.

**Acceptance Scenarios**:

1. **Given** the board is configured for the new broker, **When** it powers on, **Then** the serial log shows Wi-Fi connected, clock synced and broker connected, and a temperature, humidity and timestamp reading arrives on the new broker.
2. **Given** the board has connected, **When** a subscriber reads the status topic, **Then** it sees `online`, retained.
3. **Given** the board is running, **When** power is pulled, **Then** the broker publishes the last-will status message on the status topic.
4. **Given** a control message such as `blink` is published on the new broker's control topic, **When** the board receives it, **Then** the board handles it as before.
5. **Given** the migration, **When** subscribers compare topics, retained flags and payload formats with the old broker, **Then** they are identical.

---

### User Story 2 - The board only talks to the real broker (Priority: P1)

The owner wants the board to check the broker's certificate before sending credentials, so a fake broker on the network cannot capture the username and password. If the check fails, the board must not connect.

**Why this priority**: The current firmware accepts any certificate. Moving to a new broker is the point to close that gap, and it affects the credentials of both brokers.

**Independent Test**: Deploy with a wrong CA file and confirm the board fails the connection with a certificate error and never sends credentials. Deploy with the right CA file and confirm it connects.

**Acceptance Scenarios**:

1. **Given** the correct CA file is on the board, **When** it connects, **Then** the connection succeeds.
2. **Given** a wrong or missing CA file, **When** the board tries to connect, **Then** the connection fails with a certificate error and credentials are not sent.
3. **Given** the clock has not been synced, **When** the board is about to connect, **Then** it waits and retries the clock sync instead of connecting with a wrong date.

---

### User Story 3 - Switch broker by editing configuration only (Priority: P2)

The owner can change the broker host, port, credentials and CA by editing the configuration file and copying one CA file, without touching the program code. A documented example configuration lists every setting with placeholder values.

**Why this priority**: It makes this migration quick today and any future one cheap, and it keeps secrets out of git.

**Independent Test**: Copy the example configuration, fill in placeholders, deploy, and the board connects. A search of the repository finds no real hostnames, usernames or passwords.

**Acceptance Scenarios**:

1. **Given** the example configuration and the migration checklist, **When** the owner follows them, **Then** the board connects to the new broker without code changes.
2. **Given** the repository, **When** it is searched for broker hostnames, usernames and passwords, **Then** nothing is found.
3. **Given** a deployment, **When** the deploy script runs, **Then** the CA file is uploaded with the rest of the files.

---

### User Story 4 - An unreachable broker does not cause a reboot storm (Priority: P2)

If the broker cannot be reached, the board no longer resets itself every 10 seconds forever. It keeps running and retries at a calmer pace until the broker is back.

**Why this priority**: A bad certificate or a broker outage during the cut-over would otherwise turn into an endless reboot loop that is hard to debug.

**Independent Test**: Deploy with an unreachable broker host. The board stays up, retries with longer gaps between attempts, and connects on its own once the host is reachable.

**Acceptance Scenarios**:

1. **Given** the broker is unreachable, **When** connection attempts fail repeatedly, **Then** the board does not reset every 10 seconds.
2. **Given** the broker comes back, **When** the next retry runs, **Then** the board connects and resumes publishing.

---

### Edge Cases

- The CA file is missing from the board: the board reports a clear error and does not connect unverified.
- The CA file is in the wrong format (PEM instead of DER): the connection fails with a certificate error, and the README explains the conversion.
- The board clock is wrong (clock sync failed): certificate checks would fail, so the board retries the sync before connecting.
- The client id matches another board's: the broker disconnects one of them each time the other connects. The two ids must differ.
- The new broker deployment has been idle for 30 days: it stops, and the board's connections fail until the deployment is restarted.
- Retained messages from the old broker (status, control) are not carried over: the owner copies any retained control messages before the old broker shuts down.
- Telegraf still points to the old broker after the board has moved: Grafana shows no new data until Telegraf is re-pointed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The board MUST verify the broker's certificate against a configured CA file before sending credentials, and MUST NOT fall back to an unverified connection.
- **FR-002**: The board MUST check that the certificate matches the configured broker hostname.
- **FR-003**: The broker port and the CA file name MUST be configurable, with port 8883 as the default.
- **FR-004**: The board MUST have a correct clock before connecting to the broker, and MUST retry the clock sync if it fails instead of connecting with an unset date.
- **FR-005**: The deploy script MUST upload the CA file, and version control MUST ignore CA files and the configuration file.
- **FR-006**: The repository MUST include an example configuration listing every setting with placeholder values and no real hosts or credentials.
- **FR-007**: The README MUST document the configuration, how to obtain the CA for the broker and convert it to the format the board needs, and the broker's 30-day idle rule.
- **FR-008**: The topics, retained flags, payload formats and control subscription MUST stay unchanged: `sensors/air-sensors/dht11/temperature`, `/humidity`, `/data-timestamp` (not retained) and `sensors/air-sensors/status` (retained), with control on `devices/air-sensors/control/#`.
- **FR-009**: A migration checklist MUST cover: backing up the configuration, creating a dedicated user on the new broker (restricted to this board's topics where the broker allows it), copying retained control messages from the old broker, updating and deploying the configuration and CA, verifying on the serial log and the new broker, and re-pointing Telegraf.
- **FR-010**: The board MUST use its own broker credentials and a client id different from the mulberry sensor's.
- **FR-011**: When the broker is unreachable, the board MUST NOT reset itself in a tight loop; it MUST retry at a slower pace and recover on its own.

### Key Entities

- **Broker connection settings**: host, port, username, password, client id and CA file. Stored only in the board's configuration file.
- **CA file**: the trusted certificate authority for the broker, stored on the board and ignored by version control.
- **Topic contract**: the set of published topics, retained flags, payload formats and the control subscription that other systems (Telegraf) rely on.
- **Board status**: `online` (retained, published on connect), `offline` (retained, published on clean restart) and the last-will message (published by the broker on abrupt disconnect).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The board is deployed and publishing to the new broker before 2026-12-31 23:59 (UTC-3).
- **SC-002**: After a restart, a reading appears on the new broker within 60 seconds of power-on.
- **SC-003**: With a wrong CA file, 100% of connection attempts fail and no credentials are sent.
- **SC-004**: A search of the repository finds zero broker hostnames, usernames or passwords.
- **SC-005**: With the broker unreachable for 10 minutes, the board resets at most once, and publishes again within one retry interval after the broker returns.
- **SC-006**: A control message is handled by the board on the new broker, with the same result as on the old one.
- **SC-007**: The Grafana dashboard shows new readings after Telegraf is re-pointed, with no change to topic names.

## Assumptions

- The target is the EMQX Cloud Serverless deployment the mulberry sensor already uses (decided 2026-12-29); self-hosting and HiveMQ's migration package are out of scope.
- The owner creates the new broker user, copies the broker host and CA, and re-points Telegraf; these are manual steps outside the repository.
- The board runs MicroPython v1.23.0, which supports certificate verification with a CA file.
- The actual topics and client id are `sensors/air-sensors`, `devices/air-sensors` and `ESP32_Weather_Collector`; the README examples are out of date and will be corrected.
- Other improvements (reconnect with backoff, watchdog, control parsing fixes, tests) belong to feature `002-firmware-improvements`; this feature only adds the minimal reconnect pacing in FR-011.
- The status last-will text stays as it is today, because Telegraf may ingest it; changing it is deferred to feature 002.
- The LCD stays optional and unchanged; the vendored LCD driver is not modified.
- No automated tests exist for the board; verification is by the manual steps in the acceptance scenarios.
