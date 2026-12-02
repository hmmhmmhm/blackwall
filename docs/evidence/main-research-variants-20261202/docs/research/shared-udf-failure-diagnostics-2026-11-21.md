# Shared-board virtual CPU lockup diagnostics

A Faceclaw 38-derived virtual candidate branched to an appended Thumb UDF instruction. The candidate hash matched the previously documented negative control. On the shared experimental board, boot and main reset were observed, then the CPU lockup signal was recorded at 5,235,000,000 virtual ticks. The CLI returned nonzero and generated a failure report; no screen was claimed. The recorded CPU registers were stop PC `0xeffffffe`, CFSR `0x10001`, and HFSR `0x40000000`. [Structured evidence](../data/shared-udf-failure-diagnostics-2026-11-21.json).

The workbench now includes valid observed stop PC, CFSR and HFSR values for CPU lockup or CPU fault, and ignores invalid values. The stop PC is an observed checkpoint, not necessarily the precise faulting instruction. A new dashboard was generated from the retained observation and its data was checked; this reanalysis did not rerun the emulator. The existing generic suite passed 105 tests, including two new failure-diagnostic tests.

This is a controlled virtual failure, not a hardware test or a complete causal diagnosis. The source reference, model, observation and reports remain; verified duplicate images and fills were removed and cleanup records retained.
