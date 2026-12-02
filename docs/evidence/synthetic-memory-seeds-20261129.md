# Synthetic memory seed inventory

The retention inventory found 177 four-byte memory seed files in local simulator experiment directories. Their contents match constants in the tracked experiment tools. They are synthetic test inputs; these four-byte matches do not establish the origin or contents of other memory files.

| Local filename | Bytes, hexadecimal | Copies observed | Source |
| --- | --- | ---: | --- |
| `seed-itcm.bin` | `09 20 70 47` | 41 | [reset memory protection probe](../../tools/probe_reset_memory_protection.py) |
| `seed-padding.bin` | `09 20 70 47` | 41 | [reset memory protection probe](../../tools/probe_reset_memory_protection.py) |
| `seed-main.bin` | `d4 c3 b2 a1` | 41 | [reset memory protection probe](../../tools/probe_reset_memory_protection.py) |
| `itcm-seed.bin` | `07 20 70 47` | 54 | [Renode memory policy verifier](../../tools/verify_renode_memory_policy.py) |

The first three bytestrings correspond to little-endian constants written by the probe; the last is written from an explicit hexadecimal literal. Each inventoried file was read and compared byte for byte. In 176 cases an adjacent `probe.resc` referred to its filename. One file had no such adjacent literal match; other references were not ruled out. The files remain in place because experiment dependencies and recovery at their original paths have not been fully assessed.

This is an inventory and reconstruction record, not a fresh execution of the probes or evidence of physical-device behavior.
