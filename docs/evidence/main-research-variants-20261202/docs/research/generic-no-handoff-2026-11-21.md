# Synthetic boot without main handoff

The generic probe was run with a ten-byte synthetic boot image whose reset instruction loops at its own address, alongside a Faceclaw 39 main image. This is a virtual negative control, not a test of a real bootloader or physical hardware. The `stock24` model and its fixture assumptions apply.

At the one-second virtual limit, the observer recorded one boot reset, zero main resets, and zero dropped observer events. The workbench model classified the boundary as `main-reset-not-observed`, did not pass the run, and did not report a frame. The simple HTML report likewise shows the main reset as not observed. The observed boot reset does not establish successful firmware boot or a recovery path.

The synthetic boot bytes, hashes, and captured result are recorded in [the evidence file](../data/generic-no-handoff-2026-11-21.json). This single negative control contributes to P06 but does not complete it.
