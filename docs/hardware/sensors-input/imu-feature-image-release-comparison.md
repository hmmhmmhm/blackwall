# IMU feature image: public release comparison

The 375-byte `patchFeatureHex` value already present in the existing Git base at
`models/stock24/board.repl` has SHA-256
`16e4e9a482563c57ff82bec369464e0094d4a92140840edcaee738e201615ba7`.
The research record describes it as obtained from captured guest SRAM; that
description does not establish a physical-device capture or a chain of custody.

The byte sequence is identical to `src/imu/edmp_ram_aid_image.h` in both
[TDK/InvenSense ICM45608 release 1.0.7](https://github.com/tdk-invn-oss/motion.arduino.ICM45608/tree/10c7c929599d7c31a91eea001395a0d0c856588a)
and [release 1.1.2](https://github.com/tdk-invn-oss/motion.arduino.ICM45608/tree/b79ae575f7f310e5ae2e1164096d1a858bb74662).
Both releases contain the same BSD 3-Clause license, reproduced at
`licenses/tdk-invensense-bsd3.txt`. See `NOTICE.md` for attribution.
Exact equality establishes a publicly licensed matching byte sequence, not the
source of the capture or the firmware's SDK and algorithm version.

The comparison examined all 12 tags advertised by this upstream repository on
2026-11-29. It parsed 105 matching EDMP image, RAM, or patch headers that were
bare comma-separated byte lists. Six other matching paths were not bare byte
lists and were not parsed. Only the two releases above contained an exact or
contiguous match among the parsed files. This is a bounded comparison, not a
search of every upstream commit or every possible encoding. The newer public
B2S image remains a different image and must not be substituted for this one.
