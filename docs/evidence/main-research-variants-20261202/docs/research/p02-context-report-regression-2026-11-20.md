# P02 regression after reset-context reporting changes

Six virtual startup checks ran Faceclaw 39 main with each of three board fixtures, at direct-main reset and with the stock 2.4 bootloader fixture. Each reached the requested sampled virtual limit without recorded CPU faults or unhandled accesses; the direct-main observer saw reset for all three. One-second boot tests do not establish a main handoff.

An additional stock24 boot pair ran for eight virtual seconds, changing only the reset observer setting. The enabled observer recorded the expected main reset context; the disabled run had no sampled PC in the main region. Both reached the sampled virtual limit without recorded CPU faults or unhandled accesses. Matching configuration and these observations do not establish instruction-exact equivalence or complete observer noninterference. The input and component hashes and report hashes are in [the evidence](../data/generic-cfw-p02-context-report-evidence-2026-11-20.json). The four relevant test suites passed 66 tests. Thirteen verified duplicate input copies were removed, recovering 31,403,201 bytes; the source inputs and reports remain.

These are bounded virtual checks, not proof of complete boot, screen output, or physical compatibility. Failure classification evidence includes the retained previous tests and current regression suite; no hardware was accessed.
