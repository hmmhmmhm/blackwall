# Reference-family modified candidate frame

The `reference-candidate` frame scenario accepts a supplied image without an allowlisted candidate hash if its reference is the reviewed Faceclaw 38 image, its size and reset vectors match, the parser window matches, and the existing fixture anchors pass their checks. These checks do not prove ABI or hardware compatibility. It retains the candidate hash and reports a bounded result.

A local candidate replaced the two-byte Thumb NOP at `0x7d21c6` with `mov r8,r8`, an equivalent register-preserving instruction. A virtual direct-main run with synthetic touch and UART responses observed main reset and a first frame whose bytes matched guest SRAM. The experiment did not observe execution of the changed instruction; this is a changed-image test, not evidence that the modification affected execution. The generated copies and fill files were removed after their hashes were saved; the dashboard and captures were retained. [Evidence](../data/reference-family-candidate-frame-2026-11-20.json).

This is one reference-derived image, not general support for other layouts or arbitrary code changes. Bootloader entry for this particular candidate, cross-image behavioral differences, and physical hardware were not tested.
