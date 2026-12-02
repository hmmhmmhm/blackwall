# Static IMU write-function candidate discovery

The first 32 bytes at the independently observed stock 2.4 and Faceclaw 39 IMU write entries are identical. The same prefix occurs exactly once at an aligned address in each of the four retained stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly main images. The stock and Faceclaw39 locations have separate guest-call and buffer-capture evidence; the other two locations are static matches only. [Evidence](../data/imu-write-entry-signature-2026-11-21.json).

`blackwall check-imu-loader` now scans aligned 32-byte windows by SHA-256, reporting missing, unique or ambiguous candidates, bounded addresses and input hashes without storing the prefix bytes. It never starts firmware or automatically attaches a hook. An exact prefix alone cannot prove function semantics, reachability, ABI, or physical compatibility; an equivalent function with a changed prefix may be missed. [CLI results](../data/imu-loader-preflight-2026-11-21.json).

Three targeted tests cover missing, unique, duplicate, odd-aligned and bounded matches, malformed digest and the actual CLI; the generic suite passed 132 tests. The CLI was also run on the retained Faceclaw39 image and returned its expected unique candidate, `executed: false`, and `compatibility: unknown`. No firmware or physical device was modified.
