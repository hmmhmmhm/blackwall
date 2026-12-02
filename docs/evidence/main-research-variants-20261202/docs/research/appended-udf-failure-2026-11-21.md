# Appended-code CPU fault control

A virtual candidate based on the previously tested appended-code branch replaced the appended `NOP` with Thumb `UDF` (`00de`), leaving the rest of the fixture unchanged. The boot and main reset observers fired, the appended address `0x7df048` was observed once, and the configured return address was not observed. The frame command exited 1, reported `cpu-fault`, and did not claim a frame. The startup checkpoint recorded CFSR `0x10001` and HFSR `0x40000000`; the observed checkpoint PC was `0xeffffffe`.

The original command waited its full 120-host-second startup bound before reporting this fault. This delay remains unresolved; a lack of instruction progress alone must not be classified as a fault. A reporting change preserves validated configured PC observations in the failure witness and displays the last observed configured PC in the workbench. That address is an observation, not necessarily the exact faulting instruction. Reanalysis of the retained real failure produced a dashboard with the classification, observation and CPU registers. The frame experiment, workbench, comparison and CLI suites passed 60 tests. [Evidence](../data/appended-udf-failure-2026-11-21.json).

This is a negative virtual control, not physical hardware validation or full P09 completion.
