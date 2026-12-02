# Exact-image board selection through first frame

The `--board auto` CLI path was tested with the stock 2.4 and Faceclaw 39 main images and the stock 2.4 virtual boot image. Exact image hashes selected `stock24` and `faceclaw38` respectively. Each run used its previously exercised virtual profile, so the model configurations differ.

Each run observed the boot reset and main reset, accepted the virtual input at 30,000,000,000 ticks, and produced a nonuniform 576 × 288 first detailed frame. In each run the frame matched the same-event guest-memory read byte for byte; no collected CPU fault, lockup or unhandled access was reported. The respective first detailed frame hashes were equal, but this is not a controlled comparison of firmware behavior because the two board configurations differ. The automatically selected board is based only on the exact main-image hash and does not identify the bootloader or certify compatibility. Physical boot and arbitrary firmware remain unverified.

[Evidence and cleanup](../data/auto-board-first-frame-2026-11-21.json) list model and report hashes, scenario conditions and the verified input-copy removal. Frame captures and reports remain locally.
