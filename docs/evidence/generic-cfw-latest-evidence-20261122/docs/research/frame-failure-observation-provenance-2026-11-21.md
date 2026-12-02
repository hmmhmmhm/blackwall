# Failure observation provenance on report replay

> Historical research record. References to current behavior, tests and browser or simulator observations describe the original experiment and were not revalidated during retention. Original captures and generated reports are not included here.

When a retained frame failure witness includes configured PC observations, `frame-report` now verifies the original observation records against both the declared addresses and the witness before showing those observations. Missing, altered, or mismatched records are rejected. Historical witnesses without such observations remain supported; an observation is not asserted to be the precise faulting instruction.

The workbench, frame experiment, comparison, and CLI suites passed 61 tests, including altered and missing observation controls. Replaying the retained UDF failure generated a report that preserved `cpu-fault` and the last observed configured PC `0x7df048`. This is a report-integrity check, not a new hardware or guest execution. The 60-second diagnostic delay remains unresolved. P09 remains unverified.
