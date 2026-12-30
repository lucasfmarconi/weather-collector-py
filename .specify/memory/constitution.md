# Weather Collector Constitution

MicroPython firmware for an ESP32 with a DHT11 sensor, an optional I2C LCD and MQTT over TLS.

## Core Principles

### I. MicroPython-Only On-Board Code
Code that runs on the board MUST use only modules available in MicroPython: `machine`,
`network`, `ssl`, `ntptime`, `dht`, `time`, `json`, `umqtt.simple` and the vendored `lcd/`
driver. CPython-only libraries MUST NOT be imported on the board. Host tooling (deploy,
tests, helper scripts) MAY use CPython and its packages but MUST NOT be uploaded to the board.
Rationale: the board has limited flash and RAM, and a CPython import fails only at runtime.

### II. Secrets Never Enter Git
Hosts, usernames, passwords and keys MUST live only in the gitignored `config.py`. CA files and
private keys MUST NOT be committed (`*.der`, `*.crt`, `*.pem` stay ignored). Code, docs, tests
and commit messages MUST NOT contain real broker hostnames, usernames or passwords; examples use
placeholders, and `config.example.py` is the only committed config template.
Rationale: the repository is shared and its history is permanent.

### III. Verified TLS, Always
The board MUST verify the broker certificate (`CERT_REQUIRED` with a configured CA) and MUST NOT
fall back to `CERT_NONE` or any unverified connection, including on error paths. Credentials MUST
NOT be sent before verification succeeds. The board MUST NOT attempt a TLS connection while its
clock is unset.
Rationale: an unverified connection lets an impostor capture the broker credentials.

### IV. Stable Topic Contract
Published topics, retained flags, payload formats and the control subscription MUST NOT change
without the owner's explicit agreement, recorded in the feature spec. Downstream consumers
(Telegraf, InfluxDB, Grafana) depend on them. Any change MUST list the affected consumers and a
migration step.
Rationale: consumers live outside this repository and break silently.

### V. Test Where Possible, Checklist Where Not
There is no hardware CI. Pure logic (formatting, parsing, validation, backoff schedules) MUST sit
in modules testable on the host with `unittest` and MUST have tests. Behaviour that needs the
board MUST have a step in the README manual test checklist or the feature's `quickstart.md`.
Rationale: logic bugs are cheap to catch on a laptop, and hardware steps need to be repeatable.

## Hardware and Deployment Constraints

- Pins are fixed: DHT11 on GPIO17, LCD over SoftI2C with SDA on GPIO21 and SCL on GPIO22 at
  address 0x27, status LED on GPIO2. Changing a pin requires a constitution amendment.
- The LCD is optional: every LCD call MUST work when `lcd is None`.
- The vendored `lcd/` driver MUST be left unchanged.
- Deploy with `ampy` through `deploy.sh`; serial settings live in `.ampy`. The deploy script
  MUST upload every file the board needs, including the CA file.
- The board is mains-powered and runs a continuous loop; deep sleep is not used.

## Development Workflow

- Commits MUST be small and focused: one change per commit.
- Changes MUST be merged through a pull request.
- Every plan MUST pass a Constitution Check against this document before design and again after.
  A violation MUST be justified in the plan's Complexity Tracking table or the plan changed.
- Specs, plans and tasks live under `specs/<NNN-feature>/`.

## Governance

This constitution supersedes other practices in this repository. An amendment MUST be made in a
pull request that edits this file, states the reason, and bumps the version. Versioning follows
semantic versioning: MAJOR for removing or redefining a principle in a backward-incompatible
way, MINOR for adding a principle or section or materially expanding guidance, PATCH for
clarifications and wording. Reviewers MUST check each pull request and each plan against these
principles; unresolved violations block the merge.

**Version**: 1.0.0 | **Ratified**: 2026-12-30 | **Last Amended**: 2026-12-30
