# Boot fixture identity in reports

The generic runner's boot fixture has a stock 2.4-specific marker consumer at `0x42e582`. Its report now marks the supplied boot image as `exact-reviewed-image` only when its SHA-256 equals the reviewed stock image; all other images are `unreviewed-image`. Both cases explicitly retain `compatibility: unknown`. The workbench Firmware identity includes this fixture data. No boot image is silently rejected solely for an unrecognized hash.

A preflight with the reviewed stock image displayed the exact-image label. A separately supplied virtual boot image with its final byte changed was identified as unreviewed in a real one-second run and its workbench report data. It reached the sampling limit, but this does not establish a handoff or boot; it is a synthetic changed image, not evidence for another real bootloader version. [Evidence](../data/boot-fixture-identity-report-2026-11-21.json). The original boot image was preserved and the reconstructible changed input and run copies were removed.

The two focused reporting tests and 105 generic tests passed. Six existing board/entry smoke runs and two observer controls were rerun; details and limits are in [the P02 regression](../data/p02-boot-identity-regression-2026-11-21.json). No physical hardware was accessed.
