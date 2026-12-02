# P02 regression after RTC profile integration

The unchanged default profiles were rerun with Faceclaw 39 main across three boards and both entry modes. All six one-second runs reached their virtual limits without collected model or CPU faults. Main-reset cases observed main reset; boot-reset cases observed boot reset, but one second was insufficient to observe main reset.

Two further eight-second stock24 boot runs used the same images and settings with the entry observer enabled and disabled. The enabled run observed boot reset before main reset; the disabled run recorded no entry observation. Collected CPU faults, lockup, unsupported accesses, memory-policy violations, display, controller, system-control and RTC state other than sampled date matched. RTC dates differed by 50 ms because the asynchronous stopping points differ. These comparisons do not prove complete observer noninterference. The pre-start, timeout, fault and reporting regression suite passed 83 tests.

[Recorded evidence](../data/p02-coldboot-rtc-regression-2026-11-21.json) includes each private report hash and cleanup result. Input copies and deterministic memory fills were removed only after matching source images and preserving reports. This regression covers the existing P02 scope, not completion of P03 or a physical device.
