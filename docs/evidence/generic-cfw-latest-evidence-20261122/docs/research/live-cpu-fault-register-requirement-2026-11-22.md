# CPU fault evidence for new captures

The current generic runtime emits both CFSR and HFSR. New live executions now require both values when collecting an observation; missing values produce `observation-invalid`. New capture manifests and reports record that requirement so recovery and report interpretation apply it too. Invalid non-boolean requirement metadata is rejected rather than silently treated as legacy.

The generic host selection passed 170 tests, including missing-register, recovery and malformed-metadata controls. A new one-second virtual stock 2.4 main-reset run completed with the requirement recorded in its manifest and report and CFSR/HFSR both observed as zero. Its temporary duplicate input copies were removed; its report and observations remain. This is a bounded virtual smoke test, not a full boot or hardware test.

Historical manifests without the requirement remain recoverable for compatibility. Missing values in such legacy records are not evidence that the physical or emulated CPU had no fault. The requirement flag is metadata, not an authenticated provenance mechanism: removing or changing it in an untrusted artifact could make it look legacy. A versioned, independently authenticated observation contract and clear legacy-incomplete display remain future work.
