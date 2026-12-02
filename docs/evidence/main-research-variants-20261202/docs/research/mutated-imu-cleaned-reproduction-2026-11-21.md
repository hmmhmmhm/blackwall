# Reproducing cleaned IMU mutation reports

The recorded stock main hash and single-byte XOR recipe regenerated the exact modified main image. Using that regenerated file, the cleaned matched-fixture capture was recovered as `execution-observed` and the cleaned default-fixture capture was recovered as `model-fault`, retaining the 240-byte failure observation. Comparing the original successful capture and reconstructed report verified matching conditions and zero differing pixels. [Evidence](../data/mutated-imu-cleaned-reproduction-2026-11-21.json).

These reports reconstruct retained observations; no new guest firmware execution or physical device access occurred. The regenerated image was checked against the source and recorded hash before deletion. Original inputs and source/recovered reports remain; reconstructed boards retain private fixture bytes.
