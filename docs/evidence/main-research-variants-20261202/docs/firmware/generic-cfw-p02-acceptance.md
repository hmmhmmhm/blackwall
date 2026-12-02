# Generic CFW P02 acceptance

P02 repairs the observer/fixture API mismatch, records startup failures without inventing guest instruction counts, and checks three experimental board families with two entry modes. It does not certify full boot, display, physical hardware, firmware/bootloader compatibility, or instruction-exact observer noninterference.

- **API contract:** The boot fixture uses the complete CPU-context-capable observer from the reviewed stock24 model. The old family fixture is an actual negative control: the instrumented observer setup failed before `StartAll` with the missing `CaptureCpuContext` method, and the collector recorded `pre-start-failure`. A separate positive run started and reached its one-second virtual limit.
- **Six entry smoke cases:** Faceclaw38, stock23 and stock24 board profiles each ran from main-reset and stock-2.4 bootloader-reset with the same Faceclaw39 main image. Each reached a sampled one-second virtual limit with no collected CPU fault or unsupported access. These short boot-reset runs did not reach the main reset.
- **Observer control:** Separate same-input stock24-board boot runs with observer on and off reached an eight-second sampled limit. The enabled run observed one main-reset hit; an independently sampled PC in the disabled run was inside the supplied main-image range. Both reported a UART pre-handoff marker. This bounded comparison is not an instruction-identical trace or a direct disabled-run reset observation.
- **Failure reporting:** A real process timeout returned `host-timeout` without a fabricated instruction count. A real guest machine stop remains distinguishable from a pre-start failure; its model fault remains the primary classification. Missing and malformed observations have separate classifications.

The retained, sanitized machine-readable summary is `docs/data/generic-cfw-p02-evidence.json`; private original reports and negative-control log are identified in the local work log and [observer experiment](../research/generic-observer-matrix-2026-11-20.md). `docs/data/generic-cfw-p02-test-output.txt` records 9, 27 and 2 passing tests. Poll-based time stops can overshoot; a matching PC sample or UART marker does not establish physical timing or complete behavior.

P02 was revalidated after the P04 input-boundary change. The source change affects input length and reset-vector first-halfword checks only; the observer and failure-collection paths are unchanged. The subsequent test record contains 9, 28 and 2 passing tests. The previously recorded real-run evidence remains tied to its own earlier runtime and model hashes.

After adding no-execution preflight, P02 tests were rerun (9, 31 and 2 passed), and a real Faceclaw38 main-reset smoke reached its sampled one-second limit. Preflight shares input and model assembly with execution but explicitly does not start Renode or certify compatibility; the prior observer-control evidence keeps its original input and runtime hashes.

## Paused SRAM snapshot regression

After adding a paused display-source SRAM snapshot, all six one-second board/entry smoke cases and both eight-second observer controls reached their virtual targets without collected CPU faults or unhandled accesses. The enabled control observed main reset; both captured the UART marker. The new disabled control did not sample a main-range PC, so the earlier disabled sample remains historical evidence under its earlier runtime hash. A longer 12-second enabled run reached main reset but then stopped on a guard read; it is retained as a negative result, not a longer passing control. The snapshot branch was not triggered by these no-frame runs. [Evidence](../data/generic-cfw-p02-sram-regression-2026-11-20.json).

## Explicit container image regression

The generic runner now accepts an explicitly selected immutable local image ID, while the default pinned ID remains unchanged. The default ARM64 and explicit AMD64 paths both observed main reset in bounded one-second virtual smoke tests; the normal observer runtime and board assembly were unchanged. The AMD64 test ran via architecture translation on an ARM Mac. Earlier six-case and observer-control runs retain their original runner hashes. [Evidence](../data/generic-explicit-image-regression-2026-11-20.json).
