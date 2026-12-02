# RTC model fault reporting

The failed boot-to-screen run recorded a write of `0x2100` to the RTC counter-low register at `0x40004820`. The selected default profile disables counter writes, so the adapter's guard rejects that access regardless of its other preconditions. This identifies the model condition that rejected the recorded write; it does not establish why firmware issued the write, when exactly it happened, or physical RTC behavior. The successful earlier run had a different observed touch injection time, so matching nominal startup durations alone does not prove identical execution timing.

The workbench now shows the recorded peripheral name, operation, address, model error, observed stop PC, and the subsequent scenario error together. The stop PC is not claimed to be the access PC, and the report does not infer a chronological ordering among independently recorded fault entries. The previous dashboard remains unchanged; a new dashboard was built from the retained actual failure report and checked for the device error and scenario failure. A regression test failed before the change and passed afterward; 78 related tests passed. See [evidence](../data/rtc-fault-report-2026-11-21.json).

The RTC model and its preflight guard remain unchanged. The reason for the firmware write and a reliable supported profile for this boot combination require further investigation.
