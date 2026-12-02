# Integrated local clean-checkout verification

Recent generic runner, capture recovery, reporting and legacy virtual boot changes were assembled into a separate local review commit `70d0f4c0c935f0de7f3b279822994e748d93377c`, following the existing local review branch. The original working tree and the earlier public-branch approval request were not changed. The commit was not pushed.

A fresh local clone of that commit passed 182 generic tests, 31 boot tests and 25 package/extraction/report tests. The clone used Git's `--shared` local object store, so this checks a clean checkout but is not an independent remote clone or public availability test.

From that clone, a retained stock 2.4 package ran from main reset on the shared experimental board with the explicit 30-second virtual touch/UART scenario. The main-entry and guest-backed-frame requirements passed. The first detailed frame and its same-event guest-memory copy were identical, 165,888 bytes with SHA-256 `81200ab102c507de6a5853a33086958d16bcb93168ff631ee76b6c8c391adba2`. The package hash was `363198f8d543a5c1181d8a213e9077285cb865700a1885c8dc7c1b9324fd0e05`. Source-verified duplicate capture inputs were removed; reported free space increased by 7,593,984 bytes, potentially including concurrent activity. Reports and observations remain local.

This is one virtual direct-entry scenario on the local pinned environment. It does not establish public checkout availability, all firmware compatibility, bootloader-reset behavior, physical timing or hardware recovery. P03 and the dependent gates remain unverified; no physical device was accessed.
