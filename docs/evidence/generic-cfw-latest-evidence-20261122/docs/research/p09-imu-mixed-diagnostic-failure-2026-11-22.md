# IMU diagnostic mixed-failure validation

The capture-only diagnostic formerly accepted runner exit 2 whenever the recorded stop was `machine-stopped` and any IOM4 peer write appeared. Other recorded faults could coexist, so that rule could describe a mixed failure as the expected diagnostic model stop.

For exit 2 the diagnostic now requires the bounded observed stop pattern: one IOM4 peer write with the known address, value and access count; no CPU fault, lockup, other unhandled access, memory/system/display violation, or reported execution/cleanup error. Missing or malformed required observations fail closed. This checks a saved snapshot; even a matching snapshot does not establish the chronological first cause. Successful capture still requires the separate guest-buffer and hash checks and never asserts boot or physical sensor success.

The regression tests first reproduced 29 rejected/malformed combinations as failures, and the final diagnostic, generic and shared-board test selections passed 9, 186 and 17 tests. The current checkout workbench selection also passed 54 tests. Eleven retained real virtual reports and captured-buffer hashes, covering current-checkout and historical-source diagnostics, were revalidated against the stricter rule. No physical hardware was accessed or firmware rerun for these host-side checks.

P02 and P04 previously included the diagnostic test file as supporting evidence. Its change expands negative cases and updates the synthetic expected-stop record; the normal guest model, input parsing and P02/P04 execution paths did not change. Existing normal-path evidence retains its previously reviewed limitations. P04 remains gated by P03.
