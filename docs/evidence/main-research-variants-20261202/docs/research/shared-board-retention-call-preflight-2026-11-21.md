# Shared-board retention call inspection

When exactly one aligned retention-store signature and one aligned retention-return signature are present, `check-shared-board` decodes the Thumb BL immediately before the return site and compares its direct target with the modeled store-function entry. Missing or ambiguous sites and out-of-range call or entry addresses are reported as unavailable; a non-BL instruction or different target is reported separately. The status remains static evidence, not proof that the caller executes or that the model's stack, power, or hardware assumptions hold. Compatibility remains unknown.

The recorded stock 2.4, Faceclaw 38, Faceclaw 39, and Glassly inputs each had the expected direct call. For each, changing one call byte only in host memory changed the target and was reported as a mismatch; no firmware file was modified. [Results](../data/shared-board-retention-call-preflight-2026-11-21.json).

Seven focused preflight tests, five assembly tests and 103 existing generic tests passed. This partially improves the P05 diagnostic; it does not complete P05 or verify arbitrary firmware. No Renode execution or physical hardware access was performed in this check.
