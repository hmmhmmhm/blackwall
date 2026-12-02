# Public checkout Faceclaw 38 reproduction

The public GitHub repository was cloned afresh at `0f6c94fbbb7681b48faecfa8566e692f874e8dd4`. Its documented `blackwall faceclaw38` command, supplied the pinned Faceclaw 38 main image and the already-pulled pinned Renode image, returned exit 0 and generated its HTML report and a 576×288 modeled display frame with 5,553 nonzero pixels and no recorded GPU rejection. Its actual ARM input hash, observation values, frame hash and report hash are in [the evidence](../data/p03-public-clean-faceclaw38-2026-11-21.json).

This is the public pinned Faceclaw 38 **main-reset** profile, not the newer local generic bootloader-to-main scenario. This check does not establish a separate same-event guest-memory match, physical compatibility, native Linux or Windows execution. The local unpushed candidate remains ahead of public main, so P03 for the active generic goal remains unverified.

The container was confirmed removed. After checking the original input, deterministic fill hashes and project references, its duplicate main and fill files were deleted; the original input, complete captured SRAM snapshots, frame, logs and report remain. The private cleanup manifest records the measured free-space difference; simultaneous system activity can affect it.
