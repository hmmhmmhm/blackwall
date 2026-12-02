# IOM6 stock peer fixture comparison

The stock image sent `ff 7c 01 0f` where the Faceclaw-based virtual controller fixture expected `ff 7d 01 0f`. The existing stock board fixture contains the `7c` variant; the Faceclaw board contains `7d`. The difference is in the configured vendor startup command, not evidence that the actual controller supports arbitrary variants.

A diagnostic run changed only that fixture byte to the existing stock value while retaining the same experimental model, boot and main input. The emulated peer accepted 59 initialization commands and reported 60 replies before a later read at `0x400602b0` stopped execution (reported by a guard named `guard_iom7_tail`; the address is MSPI0 CQFLAGS). No screen was captured. A profile set to `7b` was rejected while constructing the platform, before guest execution, so it is not a guest-level negative control. The original `7d` run is the comparison that failed at the IOM6 peer check.

These are virtual fixture results with experimental PC-signature assumptions; they do not establish physical behavior or generic firmware compatibility. Production models and CLI were not changed. [Evidence](../data/iom6-peer-fixture-2026-11-21.json) and [verified duplicate cleanup](../data/iom6-peer-fixture-cleanup-2026-11-21.json) record the results and restoration paths.
