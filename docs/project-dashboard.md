# Blackwall Functional Verification Dashboard

> This published assessment used an empty private evidence root. Its 0/16
> score means the pinned private evidence was unavailable to the checker; it
> does not mean all emulator features failed. See the [clean main validation](project/clean-main-validation-2026-12-02.md)
> for the separately rerun stock scenarios and their limits.

This dashboard assesses recorded evidence in the environment where it was generated. It does not rerun emulator scenarios or establish current behavior on other machines. Historical completion records do not establish full chipset precision.

See the [project entry document](../README.md) for the project overview.

Complete a G2 hardware emulator and development tools for functional verification that can execute original stock, Faceclaw, and new CFW candidates and reproduce and compare screen, input, sensor, communication, storage, reset, and failure behavior.

**Emulator acceptance conditions met: 0.0% (0/16) — scope v3**

Operational requirements: 0/0 (excluded from product progress).

This percentage counts verified acceptance criteria; it does not estimate workload or remaining time. Partial and unverified criteria are excluded from the numerator.
Each criterion has equal weight. More small tests do not increase progress until the corresponding acceptance criterion is met.
Natural app behavior: Evidence changed or missing: review required · Integrated screen: Evidence changed or missing: review required · New CFW registration: Evidence changed or missing: review required · Integrated execution tool: Evidence changed or missing: review required. Hardware approval boundaries remain separate.

| Area | Acceptance criteria | Completion |
| --- | ---: | ---: |
| Inputs and execution foundation | 0/4 | 0.0% |
| Services, storage, and reset | 0/4 | 0.0% |
| Screen, input, and sensors | 0/4 | 0.0% |
| Peer communication, comparison, and development workflow | 0/4 | 0.0% |

## All acceptance criteria

| ID | Acceptance criteria | Status | Evidence |
| --- | --- | --- | --- |
| E01 | Pin inputs, assets, and models and reject unsuitable inputs | Evidence changed or missing: review required | [docs/offline-asset-revalidation.md](research/offline-asset-revalidation.md) |
| E02 | Reproduce original M55 reset execution and stop in a pinned environment | Evidence changed or missing: review required | [docs/simulator-environment.md](getting-started/simulator-environment.md) |
| E03 | Declared basic set of M55 exceptions, IRQ, and memory protection | Evidence changed or missing: review required | [docs/renode-memory-policy.md](architecture/renode-memory-policy.md) |
| E04 | Register new CFW candidate and check layout/compatibility profile | Evidence changed or missing: review required | [docs/firmware-candidate-registration.md](firmware/firmware-candidate-registration.md) |
| E05 | Process service and app events from original main reset | Evidence changed or missing: review required | [docs/native-main-boot-acceptance.md](firmware/native-main-boot-acceptance.md) |
| E06 | Virtual reset during execution and restart state | Evidence changed or missing: review required | [docs/active-board-reset-acceptance.md](hardware/power/active-board-reset-acceptance.md) |
| E07 | Guest persistent writes, restart reads, and range preservation | Evidence changed or missing: review required | [docs/kvtime-persistent-restart.md](hardware/cpu-memory/kvtime-persistent-restart.md) |
| E08 | Assess storage failures, interruptions, and version mismatches | Evidence changed or missing: review required | [docs/storage-failure-acceptance.md](research/storage-failure-acceptance.md) |
| E09 | Natural main UI → render → submit → 576×288 viewer | Evidence changed or missing: review required | [docs/first-native-dashboard-frame.md](hardware/display-gpu/first-native-dashboard-frame.md) |
| E10 | Continuous screen refresh according to firmware time and events | Evidence changed or missing: review required | [docs/post-screen-boot-lifecycle.md](bootloader/post-screen-boot-lifecycle.md) |
| E11 | Virtual touch/input → original consumption → state/screen change | Evidence changed or missing: review required | [docs/input-acceptance.md](research/input-acceptance.md) |
| E12 | Virtual sensor samples → FIFO/IRQ → original consumption | Evidence changed or missing: review required | [docs/sensor-task-consumption.md](hardware/sensors-input/sensor-task-consumption.md) |
| E13 | Virtual phone/peer messages → app behavior | Evidence changed or missing: review required | [docs/runtime-att-time-device-ingress.md](architecture/runtime-att-time-device-ingress.md) |
| E14 | Disconnect, delay, malformed messages, and reconnect/failure | Evidence changed or missing: review required | [docs/runtime-peer-failure-contract.md](architecture/runtime-peer-failure-contract.md) |
| E15 | Compare stock/new CFW in the same scenarios and assess regressions | Evidence changed or missing: review required | [docs/firmware-comparison-acceptance.md](firmware/firmware-comparison-acceptance.md) |
| E16 | One-command execution, scenarios, frame/events, and comparison report | Evidence changed or missing: review required | [docs/development-tools-acceptance.md](project/development-tools-acceptance.md) |

## Current integration stage

**First-screen verification checklist (including API diagnostics): 0/6 (0.0%)**

This stage percentage is not added to overall acceptance progress. Stage completion is verified using evidence hashes and verdicts.

| Stage | Acceptance criteria | Status |
| --- | --- | --- |
| M1 | Pin three originals' reset execution, saved context, RTOS waits, and provenance | Evidence changed or missing: review required |
| M2 | Establish causality between display activation producer and UI initialization input at API diagnostic boundary | Evidence changed or missing: review required |
| M3 | Execute preparation helpers and state transitions in original code to replace stub diagnostics | Evidence changed or missing: review required |
| M4 | Original scheduler resumes actual display task and invokes UI/render | Evidence changed or missing: review required |
| M5 | Generate and capture full guest frame from original render/submission | Evidence changed or missing: review required |
| M6 | Reproduce first screen from reset under same profile and compare pixels/failures | Evidence changed or missing: review required |

## Current work and next steps

- bw-0639 · Linux ARM64 contributor tests: pinned offline setup and Docker Desktop run verified (655 tests, 65 skipped); native Linux ownership mapping requires the documented preflight.
- bw-0646 · Faceclaw version write confirmation: synthetic peer accepted the second command; execution stopped at the distinct reply-ready guard. Stock capture re-audited; physical behavior remains unverified.
