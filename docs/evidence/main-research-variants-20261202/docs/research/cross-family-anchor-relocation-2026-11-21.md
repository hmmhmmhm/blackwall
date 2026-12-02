# Cross-family model address dependencies

The two current board descriptions contain 22 corresponding, different in-main PC properties across GPIO, sleep/retention, controller transport, MRAM, MSPI, OTA and XIP boundaries. At the respective configured PCs, 32-byte windows from the exact stock 2.4 and Faceclaw 38 images are byte-identical for 12 pairs and differ for 10. Faceclaw 39 and the Glassly-derived image matched Faceclaw 38 at all 22 CFW-side windows. The GPIO156 read is among the identical pairs; its 18-byte load/mask/store/return sequence is identical at stock `0x49668c` and CFW `0x48a7a4`.

These results explain why relaxing only the GPIO PC check cannot establish a shared board across the whole path. Identical bytes do not prove equivalent runtime semantics or referenced data; differing bytes may be relocations and do not themselves establish incompatibility. Some model behavior and hooks are not represented by a named `*Pc` property; bootloader PCs are outside this main-image comparison. No guard was relaxed and no common-model compatibility is claimed.

[All 22 paired properties, input hashes and 32-byte window hashes](../data/cross-family-anchor-relocation-2026-11-21.json). This static evidence supports designing bounded, version-independent peripheral contracts and targeted negative controls; it does not establish physical behavior or complete P05.
