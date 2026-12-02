# Frame difference visualization

When both verified guest frames are present, `compare-frame` writes `difference.png` and embeds it alongside the frames. White pixels mark positions with differing values; black pixels mark equal positions. The existing different-condition warning and expectation checks remain in effect. No mask is generated if a frame is unavailable.

A report generated from the retained visible-firmware-mutation captures contained a 576×288 binary mask with exactly 5,155 white pixels, matching the independently computed comparison count. The frame comparison, CLI and workbench suites passed 43 tests. [Evidence](../data/frame-difference-visualization-2026-11-21.json). This mask localizes differences but does not establish their cause or physical-device behavior.
