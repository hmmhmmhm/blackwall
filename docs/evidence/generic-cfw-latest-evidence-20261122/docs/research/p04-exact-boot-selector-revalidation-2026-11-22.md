# P04 exact boot selector revalidation

The exact-boot selector changed after the previous P04 review. Independent source review found that the change is limited to selecting a reviewed shared-board boot marker; raw image parsing, explicit prefix handling, and package extraction did not change. Existing input-format and malformed-input evidence therefore remains applicable, but does not by itself prove the new selector.

Four locally available packages were checked with `probe-main --package ... --package-boot --board shared-experimental --preflight`. The extracted main and boot hashes match the previously recorded package boundaries. Stock 2.4 selects marker PC `0x42e582`; Faceclaw 38, the locally patched Faceclaw 39 package, and the locally patched Glassly package select `0x42e56e` for the exact 2.3.0.24 boot hash. Details and source hashes are in [the machine-readable record](../data/p04-four-package-exact-boot-preflight-2026-11-22.json).

The boot fixture, shared-board, and generic probe unit suites passed: 6, 17, and 57 tests respectively. These include unknown and altered boot images and board-selection guards. An initial test invocation referenced a nonexistent module; the corrected discovery commands produced these results.

Preflight does not execute the firmware and does not establish compatibility. The package provenance limits in the previous review still apply. No physical device was accessed. The separate virtual boot experiments are documented in [the boot marker investigation](p05-stock23024-exact-boot-marker-2026-11-22.md). P04 still depends on the unverified public-clone gate P03.
