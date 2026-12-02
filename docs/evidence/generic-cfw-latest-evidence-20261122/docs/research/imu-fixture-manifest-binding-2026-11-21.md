# IMU fixture identity in captures

Capture manifest creation, recovery and first-frame comparison now verify that recorded IMU fixture source, size and SHA-256 agree with the feature bytes in the hash-checked retained board. Historical captures without this metadata remain supported. A changed metadata hash is rejected; this is a consistency check, not a signature or authenticity guarantee.

A new one-second stock virtual main-reset run with an explicit fixture successfully wrote a valid manifest and observed main entry. Its retained board and metadata passed the current identity check; an in-memory changed hash was rejected. A recovery test verifies the rejected case creates no output directory, and a comparison test rejects mismatched fixture metadata. The generic suite passed 131 tests. A retained valid first-frame capture also passed self-comparison. [Evidence](../data/imu-fixture-manifest-binding-2026-11-21.json).

The temporary fixture and verified input/fill copies were removed; original inputs, report, manifest and board remain. No physical device was accessed.
