# Generic firmware input preflight audit

The local `probe-main --preflight` path accepted the four exact stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly main images with the separately supplied stock 2.4 boot image. The image sizes, vector values and hashes are recorded in [the input audit](../data/generic-cfw-p04-input-audit-2026-11-20.json). Each result stated `executed: false` and `compatibility: unknown`; passing vector and hash inspection is not evidence that any image boots or is safe on hardware.

A one-byte-modified Faceclaw 38 candidate passed the exploratory preflight as unknown, while the pinned Faceclaw 38 frame scenario rejected it before creating an output directory. A synthetic 160-byte prefix around the Glassly raw main was explicitly stripped with `--main-offset 0xa0`, retaining different source and payload hashes. This tests explicit offset handling only; it does not validate an upstream container format, prefix contents or checksum.

The preflight rejected truncated and oversized main files, an unaligned stack, non-Thumb and out-of-image main reset vectors, and an out-of-mapping boot reset. The normal generic input and frame CLI test suites also passed. No device or Renode execution was involved in this audit. Temporary modified and malformed files were removed by the audit tool; the original supplied files were not changed.

Reproduce with `python3 tools/audit_firmware_inputs.py --stock STOCK_MAIN --faceclaw38 FACECLAW38_MAIN --faceclaw39 FACECLAW39_MAIN --glassly GLASSLY_MAIN --boot STOCK_BOOT`. The P04 gate also depends on P03 and broader review; this audit alone is not gate completion.
