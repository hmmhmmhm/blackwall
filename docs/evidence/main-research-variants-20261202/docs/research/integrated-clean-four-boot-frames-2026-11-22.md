# Four boot-reset frames from the integrated local checkout

The local checkout of commit `70d0f4c0c935f0de7f3b279822994e748d93377c` ran stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly main images with the same supplied stock 2.4 boot image, shared experimental board and 30-second precise virtual touch/UART scenario. For each run, the recorded boot reset preceded main reset, reset contexts passed the runner's verification, and the first detailed frame matched its same-event guest-memory copy. [Hashes, contexts and results](../data/integrated-clean-four-boot-frames-2026-11-22.json).

The recorded-condition comparator matched each custom firmware run against stock and found zero differing pixels in these first frames. This does not establish equal firmware behavior, physical compatibility or execution of the actual Boot ROM. The two later custom packages are locally patched outputs with the provenance limitations described in the P04 review. The checkout shares a local Git object store; it is not a public remote clone, so P03 remains unverified.

After verification, source-checked duplicate capture inputs were removed from all four runs; original packages, boot image, reports, observations, frames and comparisons remain. Cleanup-reported free-space changes may include concurrent activity. No physical hardware was accessed.
