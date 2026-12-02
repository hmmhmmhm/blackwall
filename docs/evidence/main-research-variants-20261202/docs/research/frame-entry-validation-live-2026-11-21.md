# Frame entry validation: fresh virtual execution

A fresh `blackwall frame` run supplied the reviewed Faceclaw 38 main image, stock 2.4 boot image and experimental shared-IOM fixture. The scenario used virtual touch and UART responses. It observed boot reset followed by main reset, and the strengthened validation accepted both PC/SP/VTOR contexts against their image vectors. A guest frame was captured and matched the guest SRAM snapshot; the CLI returned success and produced its HTML dashboard.

The image, fixture, frame and witness hashes, observation values and cleanup record are retained in [the evidence](../data/frame-entry-validation-live-2026-11-21.json). Duplicate image and deterministic fill copies were removed after verification; the original images and report artifacts remain. This is a stimulus-driven virtual result for one pinned combination, not physical hardware validation or evidence that all firmware is supported.
