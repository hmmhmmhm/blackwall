# Stock 2.3.0.24 boot model in the integrated local checkout

The exact-image boot marker selector and its tests were added to local review commit `52d307b659786f523a756e303384a4e35940f2cc`, following `70d0f4c`. A clean local checkout of the new commit passed 182 generic, 32 boot and 17 shared-board tests.

From that checkout, the retained stock 2.3.0.24 package was run with its own boot component on the shared experimental board. Under the 30-second precise virtual touch/UART scenario, boot reset preceded main reset and the first detailed frame matched its same-event guest-memory copy. The selected exact-boot marker consumer was `0x42e56e`; [hashes and contexts](../data/integrated-clean-23024-boot-frame-2026-11-22.json) record the result. This is not physical compatibility or a full Boot ROM test.

The checkout shares a local Git object store and the commit has not been pushed, so this does not satisfy P03's public checkout requirement. Source-verified duplicate capture inputs were removed; the original package, report and frame remain. Cleanup reported 7,819,264 additional free bytes, potentially including concurrent activity. No physical device was accessed.
