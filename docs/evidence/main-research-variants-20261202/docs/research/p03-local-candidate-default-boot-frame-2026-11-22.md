# Local candidate default-fixture boot and frame

A disposable independent `git clone --no-local` checked out local candidate `10eb6b847ccdc3f0c714bc9935d78275e379a289` without object alternates. Its own CLI ran the retained stock 2.4 package with its package boot, shared experimental board and the existing default board fixture; no external IMU base or feature fixture was supplied. This specifically checks the existing default behavior on the same candidate revision that was used for the redacted diagnostic and 241-test hydrated suite.

In the virtual run the boot reset was observed before main reset. With the selected precise 30-second virtual touch/UART stimulus, the first detailed 576 × 288 frame matched its same-event guest-memory capture. The recorded CPU fault registers and collected unhandled accesses were zero. [Input, fixture, model, timer, entry, report and frame hashes](../data/p03-local-candidate-default-boot-frame-2026-11-22.json). This does not establish an unstimulated boot, physical hardware compatibility, or Boot ROM behavior.

The disposable clone was removed. Four source-verified duplicate input/fill copies were removed from the private capture; the original package, report and frame remain. The cleanup journal reported 7,753,728 additional free bytes, potentially including concurrent activity. No physical hardware was accessed.

This confirms the local candidate's default execution path, not remote/public checkout reproducibility. The historical embedded data's source/distribution basis, reachable history review and final external publication remain separate unresolved items. P03 remains unverified.
