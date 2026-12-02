# Static CFW display/input anchor comparison — 2026-11-20

The Faceclaw 38 stimulus-driven frame profile contains image-specific ARM addresses. We compared a 32-byte window at each of its 54 image-mapped integer addresses against locally retained Faceclaw 39 and Glassly main images. The reference file was checked against the profile's SHA-256 before comparison. This is static byte matching, not a disassembly, execution trace, ABI check, or permission to reuse a hook.

| Candidate | Unique same-offset windows | Unique moved windows | Ambiguous windows | Missing windows |
| --- | ---: | ---: | ---: | ---: |
| Faceclaw 39 | 46 | 3 | 4 | 1 |
| Glassly | 46 | 2 | 4 | 2 |

The four ambiguous windows also match at the original offsets but occur at more than one location. Both candidates lack an exact 32-byte match for `ui.parser_boundary`. Both have a unique relocated match for `wake.scheduler_call_target` and `flow.forward`. The Faceclaw 38 `wake.hook_fallback` window has one relocated match in Faceclaw 39 and no exact match in Glassly. Matching windows do not establish function identity, pointer validity, call conventions, or behavior. No candidate profile was modified and no new screen was claimed.

Reproduce with `python3 tools/compare_firmware_anchors.py --reference FACECLAW38_RAW --candidate CANDIDATE_RAW --profile models/faceclaw38/touch-profile.json`. Output contains hashes, anchor names, offsets and match counts, but not firmware bytes. Detailed results remain in the local private simulator directory as `faceclaw39-anchor-static-20261120.json` and `glassly-anchor-static-20261120.json`. Next verify patch-source symbols, call sites and runtime context before constructing any candidate stimulus profile; ambiguous or missing anchors must not be silently substituted.

## Parser boundary follow-up

The missing window at `0x44484a` is explained by a version-specific Thumb `BL` operand, not by disappearance of the call site. For each of the three retained images, the four bytes at this address matched the `new` bytes of that image's pinned patch record. Capstone 5.0.7 decoded the branch destinations as follows:

| Image | Pinned source | Decoded destination |
| --- | --- | --- |
| Faceclaw 38 | [g2flash 845f665](https://github.com/jimrandomh/g2flash/blob/845f665e0dfdcfd06b7d3a294388de6f17a5bd59/patches/gesture_fwd.c) | `0x7d5544` |
| Faceclaw 39 | [g2flash ce9e72e](https://github.com/jimrandomh/g2flash/blob/ce9e72ecf8c8ff1790644bd18186fc0bc3ea1774/patches/gesture_fwd.c) | `0x7d4274` |
| Glassly | [tetramo-labs/g2flash cc598c7](https://github.com/tetramo-labs/g2flash/blob/cc598c7d9ad17cf23c253ee4aa6aa84fed051900/patches/gesture_fwd.c) | `0x7db980` |

Each patch record identifies this call as the `gesture_ring_press_mode` hook; its source describes forwarding qualified input while returning the stock mode lookup result. The differing branch operands explain why a strict 32-byte same-window search failed, but do not prove that the complete target functions, runtime state, or all call paths are equivalent. Retained hashes, commit identifiers and decoded targets are in `docs/data/cfw-parser-branch-evidence-2026-11-20.json`; no firmware bytes are included. The remaining moved, missing and ambiguous anchors still require separate source and runtime checks before any profile is reused.

## Wake call and observer offsets

The profile's `wake.scheduler_call_target` is reached from the stock call site `0x467d68`. In all three retained images, that call's four bytes match the corresponding pinned source patch record for `faceclaw_display_start`. Thumb decoding gives `0x7d3c00` for Faceclaw 38, `0x7d15ac` for Faceclaw 39 and `0x7d557c` for Glassly. This supplies a source-backed reason for the moved entry, rather than relying only on a byte search.

The existing Faceclaw 38 runner additionally hardcodes observation points at offsets `0x14`, `0x74`, `0x7e` and `0x8e` from that entry. At each of those positions, the 16-byte reference window also matches at the corresponding offset in Faceclaw 39 and occurs once in that image. Glassly matches at the entry and `0x14`, but differs at the other three relative positions; the `0x8e` reference window has no exact match anywhere in that image. These are static comparisons, not proof that execution reaches the points or that behavior and runtime data match. The existing runner must not reuse the Faceclaw 38 hardcoded points for Glassly. Source commits, input hashes, targets, window equality and occurrence counts are in `docs/data/cfw-wake-branch-evidence-2026-11-20.json`.
