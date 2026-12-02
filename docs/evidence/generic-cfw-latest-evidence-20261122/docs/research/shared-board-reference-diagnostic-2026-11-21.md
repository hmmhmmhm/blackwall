# Shared-board fixed-address reference diagnostics

`check-board` and `probe-main --preflight --reference-main` now accept the shared experimental board with the hash-pinned stock 2.4 main as reference. The audit reconstructs and hashes the actual shared board before inspecting the configured main-code PC windows. It does not change those addresses or block exploratory preflight; `check-board` retains its nonzero exit for changed windows.

Against the stock reference, the 22 inspected windows matched stock and differed at those same offsets for Faceclaw38, Faceclaw39 and Glassly. Those three images have separately reached a first modeled frame with the shared board, so these differences are not an incompatibility verdict. The four selected signature checks remain a separate, incomplete static analysis. Both reports retain `compatibility: unknown`. [Evidence](../data/shared-board-reference-diagnostic-2026-11-21.json).

The generic suite passed 129 tests and the anchor-audit suite passed eight, including a synthetic changed-window control. The CLI preflight on Faceclaw39 returned the anchor and signature evidence without starting Renode. No firmware or physical device was modified. The audit covers configured board PC fields, not every model assumption or execution path; user-supplied IMU fixture content changes the final board hash but not these PC fields.
