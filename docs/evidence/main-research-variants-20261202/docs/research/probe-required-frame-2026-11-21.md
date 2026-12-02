# Required guest-backed frame

`probe-main --require-frame` requires the same entry and context evidence used by the workbench pass condition and a captured frame matching a paused guest SRAM snapshot. The dashboard remains available when the requirement is unmet. The generic probe does not inject the input used by separate pinned frame scenarios.

A fresh Faceclaw 39 direct-main virtual run observed main reset but no frame and correctly exited 1, retaining its dashboard. Nineteen workbench tests passed; their positive frame control uses synthetic test data and is not a firmware execution. [Evidence](../data/probe-required-frame-2026-11-21.json). This does not validate arbitrary firmware or physical hardware.
