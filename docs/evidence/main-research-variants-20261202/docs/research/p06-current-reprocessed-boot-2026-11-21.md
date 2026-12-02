# Reprocessing retained boot-to-frame observations

Two retained shared-board captures contain stock 2.4 bootloader → Faceclaw 38 and stock 2.4 bootloader → Glassly observations. Their retained model, runtime and frame components were checked against the hashes in each report before reuse. Both use the current shared board and the same generic execution runtime. The original captured observations and framebuffer files were then processed by the current report code into separate directories; the source captures were not modified.

In each reconstructed report, boot reset precedes main reset, the execution classification is `execution-observed`, and the first detailed frame matches its same-event guest-memory capture. [Evidence](../data/p06-current-reprocessed-boot-2026-11-21.json). The observations were produced by earlier real virtual executions; report reprocessing is not a new firmware run, observer noninterference proof, or physical compatibility test. The original runtime/model hashes remain attached to the results rather than being replaced with current report-code hashes.

Only display-evidence copies required by the separate reconstructed reports were created; no firmware copy was made. The original images, original captures and both reconstructed reports remain local. This is partial P06/P07 evidence; their scope and prerequisite gates remain unverified.
