# P02 revalidation after shared-board integration

The optional shared board changed the generic runner and CLI, so the earlier P02 claim no longer matched the current runner hash. This review uses new executions and does not replace historical evidence.

| Criterion | Evidence | Limit |
| --- | --- | --- |
| API contract | Current observer/fixture tests and a deliberately missing `CaptureCpuContext` method produced an observer-setup pre-start error before `StartAll`. | The negative fixture intentionally changes the virtual model; it is not a hardware failure. |
| Six entry smokes | Three existing board profiles with main-reset and boot-reset each reached the one-second sampled virtual limit without a recorded fault. | The boot-reset cases did not reach main reset in the one-second window. |
| Observer control | With the same stock24-board input, observer-on and observer-off boot runs reached the eight-second sampled limit and recorded the pre-handoff UART marker. The enabled run observed main reset. | The disabled run did not directly observe main reset; this does not establish instruction-identical behavior. |
| Failure report | A deliberately changed virtual main image produced a real model-guard stop and generated a report. A real owned local process timed out through the collector, which distinguished that from the pre-start error. | The timeout control is a local process, not a Docker timeout. The guest mutation is not a physical-device test. |

The current generic suite passed 103 tests and shared-board assembly passed five. [Matrix and observer results](../data/p02-shared-board-regression-2026-11-21.json), [failure controls](../data/p02-current-failure-controls-2026-11-21.json), and [test output](../data/p02-shared-board-current-tests-2026-11-21.txt) record the checks. Private logs, generated reports, and cleanup records remain outside Git. The result does not establish arbitrary-firmware compatibility or complete boot.
