# Optional IMU feature fixture

The user approved an optional explicitly supplied 375-byte feature file with the existing board fixture as fallback. The generic probe rejects wrong sizes before execution, records the selected source and SHA-256, and includes the bytes in its privately retained board model. Strict transfer-byte validation remains active and selecting a fixture does not establish compatibility.

A stock 2.4 virtual main-reset execution with a supplied fixture matching the default reached the 30-second input and produced a first detailed frame matching guest memory. A fixture with a changed first byte stopped at virtual 7.9177 seconds on an IOM4 peer write; the CLI exited nonzero. The generic suite passed 129 tests. No physical hardware was accessed and these runs do not establish full boot or general firmware support. [Structured evidence](../data/imu-feature-fixture-override-2026-11-21.json).

The two temporary fixture files were generated from the existing local board fixture and removed after exact-byte checks. Verified duplicate firmware and deterministic fills were removed from both captures; the reports, model files and original inputs remain private.
