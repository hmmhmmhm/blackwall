# Generic reset context reporting audit

> Historical research record. Statements about current behavior, test results and browser observations describe the original experiment and have not been revalidated here. Original captures and screenshots are not included in this snapshot.

The generic runner distinguishes observation of the main reset PC from verification of the accompanying stack pointer and vector table. Previously, the workbench checked the latter, but the standalone report and comparison summary omitted it. A PC hit alone is not evidence that the complete reset context matches the supplied image.

A shared check now reports `verified`, `mismatch`, or `unavailable` in standalone reports and comparisons, and the workbench uses the same check. PC observation remains separately reported. A regression test exercised a correct PC with a wrong stack pointer and then a missing stack pointer. The three generic input, workbench, and boot-failure suites passed 64 tests. Reprocessing the retained `generic-boot-faceclaw39-context-20261120-01/report.json` reported `main_entry: observed`, `reset_context: verified`, and `frame_observed: false`; no emulator rerun was performed.

This is a reporting correction and partial failure-diagnostic evidence. It does not prove a complete boot, display, physical compatibility, or completion of P09.
