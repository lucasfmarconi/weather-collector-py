---
description: "Task list for the broker migration"
---

# Tasks: Broker Migration

**Input**: Design documents from `specs/001-broker-migration/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Host `unittest` for pure logic only (`calc.py`, already written). Everything that needs the board is a manual step from `quickstart.md`.

**Deadline**: deployed and publishing on the new broker before 2026-12-31 23:59 (UTC-3).

**Organization**: grouped by user story. US1 and US2 are both P1 and touch the same connect function, so they ship together: constitution principle III forbids deploying US1 without US2's certificate verification.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: US1 to US4, from spec.md
- One commit per task or small group of tasks (constitution: small focused commits)

---

## Phase 1: Setup

**Purpose**: repository hygiene and local inputs

- [ ] T001 [P] Add `*.der`, `*.crt`, `*.pem` and `__pycache__/` to `.gitignore` (keep `config.py` and `umqtt/simple.py`)
- [ ] T002 [P] Create `config.example.py` listing every key from `contracts/config.md` with placeholder values only (no real host, user, password or client id of another board)
- [ ] T003 Place the CA file `emqxsl-ca.der` in the project root, copied from `../watering-control-py/emqxsl-ca.der` or converted from the EMQX console download with `openssl x509 -in emqxsl-ca.crt -outform der -out emqxsl-ca.der`. Local only: it must not show in `git status` after T001
- [x] T004 `calc.py` (`retry_delay`, `clock_is_set`) and `tests/test_calc.py` exist and pass: `python3 -m unittest discover -s tests`

---

## Phase 2: Foundational (blocks all stories)

**Purpose**: configuration and deploy plumbing every story needs

- [ ] T005 In `main.py`, `import calc` and read the optional settings with `getattr(config, KEY, default)`: `MQTT_PORT` default 8883 and `MQTT_CA_FILE` default `emqxsl-ca.der`, per `data-model.md` Broker connection settings (`MQTT_PORT`, `MQTT_CA_FILE`) and `contracts/config.md`. Keep every existing key name
- [ ] T006 [P] In `deploy.sh`, upload `calc.py` and the CA file(s) matching `*.der` in the project root with `ampy put`, and print a warning (not an error) if no `.der` exists. Keep the single-file mode (`./deploy.sh <file>`) working

**Checkpoint**: config defaults and deploy are ready; story work can start.

---

## Phase 3: User Story 1 - Readings keep flowing after the old broker shuts down (Priority: P1) 🎯 MVP

**Goal**: the board publishes the same topics to the new broker.

**Independent Test**: `quickstart.md` steps 2, 3 and 4 (readings, retained `online`, `blink` control message) on the EMQX broker. Requires US2's verification code before it is deployed.

- [ ] T007 [US1] In `main.py` `connect_to_mqtt_broker()`, pass `port=MQTT_PORT` to `MQTTClient` (`data-model.md` Broker connection settings, `MQTT_PORT`)
- [ ] T008 [US1] Review `main.py` publish and subscribe code against `contracts/mqtt-topics.md`: topics, retained flags, payload formats, last-will text and the `<sub>/control/#` subscription must be unchanged (FR-008). Change nothing; if a difference is found, stop and report it

---

## Phase 4: User Story 2 - The board only talks to the real broker (Priority: P1)

**Goal**: certificate verified before any credentials are sent; no unverified path; no TLS with an unset clock.

**Independent Test**: `quickstart.md` steps 5 (wrong CA), 6 (wrong hostname) and 7 (missing CA file), plus the happy path with the right CA.

- [ ] T009 [P] [US2] In `boot.py`, wrap `ntptime.settime()` in `try/except`, retry up to 5 times 3 s apart, print the outcome and never raise, so a failed sync no longer stops boot (FR-004)
- [ ] T010 [US2] In `main.py`, add `ensure_clock()` that returns True if `calc.clock_is_set(time.gmtime()[0])`, otherwise tries `ntptime.settime()` once inside `try/except` and re-checks; it must never raise
- [ ] T011 [US2] In `main.py` `connect_to_mqtt_broker()`, build the context with `load_verify_locations(cadata=<bytes read from MQTT_CA_FILE>)` and `verify_mode = ssl.CERT_REQUIRED`; remove `ssl.CERT_NONE`. If the CA file is missing, raise a clear error naming the file instead of connecting (FR-001, FR-002, constitution III)
- [ ] T012 [US2] In `main.py`, call `ensure_clock()` before the TLS connect and skip the attempt when it returns False, showing "Syncing clock..." through the existing guarded LCD helpers (`lcd is None` must stay safe)

**Checkpoint**: US1 and US2 together are the deployable MVP.

---

## Phase 5: User Story 3 - Switch broker by editing configuration only (Priority: P2)

**Goal**: the owner can repeat or change the migration from `config.example.py` and the README, with no real secrets in git.

**Independent Test**: follow the README from a clean checkout plus `config.example.py`; `quickstart.md` step 10 finds no hostnames or credentials.

- [ ] T013 [US3] In `README.md`, update the configuration table (add `MQTT_PORT`, `MQTT_CA_FILE`, point to `config.example.py`), replace the topic examples with the real values `sensors/air-sensors` and `devices/air-sensors`, and document `calc.py`, `tests/` and the `.der` file in the file table
- [ ] T014 [US3] In `README.md`, add a TLS section: how to get the CA for the chosen broker, the PEM to DER conversion command, the 30-day idle rule of EMQX Cloud Serverless (FR-007)
- [ ] T015 [US3] In `README.md`, add the migration checklist from FR-009 (back up config, create a dedicated user with an ACL limited to this board's topics, copy retained control messages from the old broker, deploy config and CA, verify, re-point Telegraf), and a pointer to `specs/001-broker-migration/quickstart.md` as the manual test checklist plus the host test command
- [ ] T016 [US3] Run the `quickstart.md` step 10 `git grep` and `git status --short`; fix anything that leaks a hostname, username or password, and confirm `config.py` and `*.der` are not tracked

---

## Phase 6: User Story 4 - An unreachable broker does not cause a reboot storm (Priority: P2)

**Goal**: connection failures retry in place with growing delays and never trigger `machine.reset()`.

**Independent Test**: `quickstart.md` step 8 (unreachable broker for 10 minutes).

- [ ] T017 [US4] In `main.py`, add `connect_with_retry()` that loops: `ensure_clock()`, then connect and subscribe; on any `OSError` or the missing-CA error, print the reason, show it and the wait on the LCD, sleep `calc.retry_delay(attempt)`, increment `attempt`; reset `attempt` to 0 on success. Replace the startup `try/except OSError` that calls `restart()` with it (FR-011)
- [ ] T018 [US4] In `main.py`, change the main loop `except OSError` branch to call `connect_with_retry()` (rebinding the global `mqtt_client` and resubscribing) instead of `restart()`. `restart()` stays only for the `restart` control command

---

## Phase 7: Bench verification and cut-over

**Purpose**: prove it on the board, then move production. Depends on all phases above.

- [ ] T019 Deploy with `./deploy.sh` (close any `screen` session first) and run `quickstart.md` steps 0 to 4: host tests, happy path on EMQX, last will, control message
- [ ] T020 Run `quickstart.md` steps 5, 6 and 7: wrong CA, **wrong hostname (closes the open question on hostname checking; if the connection succeeds, stop and revisit research.md R2)**, missing CA file. Restore the right settings afterwards
- [ ] T021 Run `quickstart.md` step 8 (unreachable broker, 10 minutes) and step 9 (clock gate by code reading, optional UDP 123 block)
- [ ] T022 Owner cut-over (`quickstart.md` step 11), before 2026-12-31 23:59 UTC-3: copy retained control messages from HiveMQ, re-point Telegraf to EMQX with its own credentials, confirm new data in InfluxDB and Grafana (SC-007)
- [ ] T023 Tidy before the pull request: remove the Sync Impact Report comment at the top of `.specify/memory/constitution.md`, and confirm `git status` lists only intended files

---

## Dependencies and Execution Order

- Phase 1 then Phase 2, in order. T001 and T002 are parallel; T003 needs T001 so the CA stays untracked; T006 is parallel with T005 (different files).
- Phase 3 and Phase 4 both edit `main.py` `connect_to_mqtt_broker()`: do T007 first, then T011, one at a time. T009 (`boot.py`) is parallel with them.
- US1 and US2 are one deployable unit (constitution III). Do not deploy after T007 alone.
- Phase 5 (README) can run in parallel with Phase 6 (different files) once Phase 2 is done.
- Phase 6 needs T010 (`ensure_clock`) and T011.
- Phase 7 needs everything. T019 before T020 to T022.

```text
T001,T002 -> T003 -> T005,T006 -> T007 -> T011 -> T012 -> T017 -> T018 -> T019 -> T020,T021 -> T022
                                  T009 (parallel)  T010 -> T011                T013..T016 (parallel after Phase 2)
```

## Parallel Opportunities

- T001 with T002
- T005 with T006
- T009 with T007/T010/T011 (different file)
- T013 to T016 (README) with T017 and T018 (`main.py`)

## Implementation Strategy

1. **MVP (ship first)**: Phases 1, 2, 3, 4 and the bench steps T019 and T020. That gives verified TLS on the new broker with the same topics.
2. Add Phase 6 (retry) before cut-over if time allows; it protects the board during the broker switch. With the 2026-12-31 deadline, T022 must not wait for Phase 5's README work.
3. Do Phase 5 (README) and T023 after the cut-over, still before the pull request.
4. Commit per task group, run `python3 -m unittest discover -s tests` before each commit that touches `calc.py`.
