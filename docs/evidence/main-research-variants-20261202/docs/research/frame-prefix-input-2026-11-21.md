# Explicit main-image offset for frame scenarios

`blackwall frame --main-offset` accepts a known prefix on a raw input, checks the extracted vector layout, runs the selected scenario's existing image and anchor checks, and records source and payload hashes and sizes in `frame-input.json`. The option is not an automatic format detector and cannot be combined with `--package`.

A synthetic 160-byte prefix followed by a reviewed reference-layout modified ARM candidate was supplied to the boot-reset frame scenario. The extracted hash matched the expected candidate; boot reset, main reset, appended-code entry and return were observed, and the resulting frame matched guest SRAM. The CLI, package extraction, generic input and stock-frame suites passed 72 tests. [Evidence](../data/frame-prefix-input-2026-11-21.json).

The prefix was constructed solely for the test; no upstream package structure or checksum is implied. The scenario uses virtual touch and UART responses and does not establish arbitrary firmware or physical compatibility.
