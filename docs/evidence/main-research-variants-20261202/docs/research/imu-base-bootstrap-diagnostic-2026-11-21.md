# IMU base bootstrap diagnostic — 2026-11-21

A private diagnostic tested whether a redacted source bundle can observe the stock firmware's 375-byte IMU request without being given the existing base fixture. The diagnostic is not a normal boot profile and is not a release-ready feature.

## Inputs and model

The source bundle was `p03-redacted-review-source-20261121-02.tar.gz`, SHA-256 `3da2f1bb17bf40a3d4dce64a5ccfbe27411241f5a5740630267723d461e4a62c`. The stock 2.4.0.24 package supplied the bootloader and main images; main SHA-256 `df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a`, boot SHA-256 `ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665`. In a disposable copy only, the redacted fixture was replaced with 375 zero bytes and the diagnostic model's dependent hashes were updated. The four changed model inputs are preserved privately with the reports. The standard model and its checks were not changed. No physical hardware was involved.

## Results

| Run | Observations | Interpretation |
| --- | --- | --- |
| Synthetic-zero model, bootloader reset, 12 virtual seconds | Boot and main reset were observed; no IMU request was captured before the time limit. The generic command exited 0 with a warning. | Inconclusive capture; command success is not capture success. Report SHA-256 `cb53727e65c66b9cd73a86d687747d2786deda994e8e104bbd108163e9ad4517`. |
| Synthetic-zero model, direct main reset | One 375-byte guest request buffer was captured; the model then stopped on an IOM4 peer write, with feature loading incomplete. The command exited 2. | Diagnostic capture, not a successful boot or sensor acceptance. Captured data SHA-256 `16e4e9a482563c57ff82bec369464e0094d4a92140840edcaee738e201615ba7`; report SHA-256 `6e2590305b2aa00d7ae445c710f244699950fdd6e696ab3b478d3e7b31501d5b`. |
| Fresh redacted source, captured data supplied explicitly, stock bootloader reset | Boot reset preceded main reset; the report recorded six display captures, including a detailed guest snapshot, and no unhandled accesses. Required main-entry, capture and frame checks passed. | A separate reconstructed-model test reached an observed frame; this does not validate physical hardware or full boot. Report SHA-256 `be82fe1b5824504d09f98f7e264576e7a05d4972760fbe370206f69959d01198`. |

The captured hash matches the existing base fixture. Capture occurs at an observed guest call using a firmware-specific signature and register assumptions; it does not establish that an actual sensor accepted the bytes. This does not prove support for other firmware, variants, or IMU payloads.

A production bootstrap command would need a separate bounded diagnostic mode, explicit failure for zero or ambiguous captures, provenance and exact output hashing, and an explicit user-supplied transition to normal execution. It must never report a diagnostic capture as a boot or device pass. At the time of this experiment the generic command lacked that contract. P03 remained incomplete.

The three reports, capture, altered diagnostic inputs and cleanup journals remain in the local simulator directory. Reproducible generated firmware and memory copies were removed with `clean-capture` after source verification; its per-run journals record actual free-space readings. The original package and captured data remain intact.

## Standalone diagnostic prototype

`tools/imu_bootstrap_diagnostic.py` automates the direct-main diagnostic using the specific history-free redacted v2 source tree. The source is trusted executable code; the tool checks the four model-related files against the recorded version, not every file in the tree. The tool copies that tree to a temporary directory, constructs and hash-checks the synthetic model there, and preserves the caller's source. It requires a new output directory and rejects symlinks in the source tree. It does not apply a captured fixture to a subsequent normal run.

```sh
python3 tools/imu_bootstrap_diagnostic.py \
  --source /path/to/redacted-v2-source \
  --package /path/to/stock-package.bin \
  --output /path/to/new-diagnostic-output
```

Exit 0 means exactly one bounded, hash-checked capture was found, not that the emulated firmware or IMU passed. The separate `imu-bootstrap-diagnostic.json` records the execution return code and model and capture hashes. The output report retains the actual failure; the observed payload is `exports/imu-feature-observed.bin`. Normal execution still requires an explicit `--imu-base-fixture` and checks the exact expected base hash. Signature or ABI support for another image remains unknown. The diagnostic still depends on the separately retained redacted source bundle, pinned runtime and firmware package; it is not yet an independently distributed public workflow.

The standalone prototype was exercised with the same stock package. It captured the expected 375-byte SHA-256 above while the underlying runner exited 2 with a model fault. The report SHA-256 is `1d706634f264de60898d46513f333e3e8aae67cc5c53d447dfd7a0c8dce4a`. Generated main/SRAM/ITCM copies were removed after verification; the cleanup journal recorded a free-space increase of 7,565,312 bytes. Captured data, reports and source inputs remain.

### Invocation validation

The diagnostic also checks that the retained report identifies the supplied package, corresponding raw main, direct-main entry, requested virtual/wall limits, synthetic model hashes and expected observer. A runner exit of 2 is accepted as a capture-only result only when the report records the expected IOM4 peer-write machine stop. Invalid report shapes are rejected. These checks bind the result to the reported invocation but do not authenticate the rest of the caller-supplied source tree or prove physical IMU behavior.

The hardened command was rerun with the stock package: report SHA-256 `1aefa16c27c78b39ec9d0094ce908390cf0a6d908589717ed6400f12ec4937f4`; the underlying IOM4 model stop and the captured hash remained as above. Eleven `test_imu*py` tests passed, including wrong package, model, observer, board, stop and malformed-report cases. Three reproducible generated inputs were removed; the cleanup journal recorded 7,626,752 bytes more free space.

The P04 gate's latest prior claim references older hashes for `blackwall`, `tools/generic_main_probe.py`, and `tests/test_generic_main_probe.py`. Those references need substantive re-review after the changes; replacing hashes alone would not prove the gate. P03 independent public reproducibility is also still required.

### Independent local source reconstruction

The optional `--source-manifest /path/to/manifest.json` verifies the complete file list and SHA-256 of the temporary copied source tree before any copied code is executed, ignoring only Python cache artifacts excluded from the copy. The manifest itself must be authenticated separately; matching a caller-supplied manifest does not establish its origin or redistribution rights. Without this option only the four model inputs are pinned, as described above.

The v2 archive was verified against SHA-256 `3da2f1bb17bf40a3d4dce64a5ccfbe27411241f5a5740630267723d461e4a62c`, safely extracted into a newly created temporary directory, and compared with the retained 2,128-file manifest, SHA-256 `ef141469e927c5183726b24b57f55903f4e91dc0c4173f2d355ea55d59caa3ab`. The diagnostic completed with the same capture hash and the documented IOM4 model stop; report SHA-256 `1eec1fc2d2b6f4e311fcc3ee8e3a30f6567ad33a87a25ccf32306383bab2c03d`. The temporary source copy was removed automatically. Three generated input copies were removed with a journaled free-space increase of 7,626,752 bytes. Source archive, manifest, stock input, capture and report were retained.

This is local-source reproducibility on macOS ARM64, not an independent public checkout, clean-cache pull, or proof of artifact redistribution rights. The candidate source and model provenance still require review before a public release; P03 remains unverified. Test `test_imu_bootstrap_diagnostic.py` also rejects a modified file, an unexpected file, and an invalid manifest path.

### Faceclaw 38 direct-main diagnostic

Using the retained Faceclaw 38 package and the verified v2 source manifest, the same synthetic-zero diagnostic observed exactly one 375-byte guest request. Main SHA-256 `4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f`; captured SHA-256 matches the stock diagnostic above. The underlying runner stopped with the expected IOM4 model fault, and the report SHA-256 is `b3e045b31694b96b849cfba5773a2d41b2130b81e85415725b1791aa5da74181`. This is a direct-main diagnostic observation, not a boot, full Faceclaw test, or physical sensor validation. The report and capture remain private; three generated duplicate inputs were removed after checks and the cleanup journal recorded 7,749,632 bytes more free space.

### Raw main-image input

The standalone diagnostic accepts either `--package PACKAGE` or `--main-image RAW_MAIN`, exclusively. The raw option starts at the main reset, takes an unprefixed image at offset zero, and requires both the source and main hashes in the report to match the supplied file. It does not accept a boot image or a prefixed raw input; the regular `probe-main` command has separate input and boot options.

The Faceclaw 38 raw main (SHA-256 `4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f`) was extracted from the retained package into a temporary directory and supplied via `--main-image`. The direct-main diagnostic captured the same 375-byte request hash documented above, with the same expected IOM4 stop and runner exit 2. Report SHA-256 `db92d32889b251ac257d87c500210fe95bfb60f12e9d6632e8a1acbb8d7f07a0`. This is capture-only evidence, not a successful boot. The temporary extraction and three reproducible capture inputs were removed; the recorded cleanup free-space increase for the latter was 7,757,824 bytes. The original package and report remain.

### Current checkout

Run the diagnostic directly from a trusted checkout with a local firmware package or unprefixed raw main image and a new private output directory outside the checkout. The pinned Renode runtime is required.

```sh
python3 tools/imu_bootstrap_diagnostic.py \
  --package /path/to/firmware-package.bin \
  --output /path/to/new-diagnostic-output
```

Use `--main-image` in place of `--package` for an unprefixed raw main image. Either the original board or its exact redacted template can produce the hash-pinned synthetic-zero model in memory. The diagnostic observes direct main reset and verifies one guest request against the expected base fixture digest. The summary and export are `imu-bootstrap-diagnostic.json` and `exports/imu-feature-observed.bin`. Exit 0 indicates the capture passed validation. The execution report still records the actual stop and this diagnostic does not certify boot or sensor behavior. No second run is launched. A separate normal probe against the redacted template can explicitly supply the captured file as `--imu-base-fixture`.

Use the optional `--source` and `--source-manifest` arguments to reproduce the historical redacted v2 workflow described above.
