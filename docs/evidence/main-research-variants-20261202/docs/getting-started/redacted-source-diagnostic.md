# Using a redacted source tree

Some history-free source snapshots replace the shared board's 375-byte IMU base field with a marker. The usual unredacted board does not require this workflow. For a redacted snapshot, a matching base file must be supplied explicitly; the tool checks its exact size and SHA-256. This base is distinct from the optional `--imu-feature-fixture` override.

Set up Python and the pinned Renode Docker image using the [report quickstart](emulator-report-quickstart.md) before running the diagnostic.

## 1. Capture the guest request from the current checkout

The current checkout can capture the base request without a separate historical source directory, including when the board's base field is redacted:

```sh
python3 tools/imu_bootstrap_diagnostic.py \
  --package /path/to/stock-package.bin \
  --output /path/to/new-diagnostic-output
```

For an unprefixed raw main image, use `--main-image /path/to/main.bin` in place of the package argument. The diagnostic starts at main reset and supports the current redacted board. The current-source path was exercised with stock 2.4 in a local redacted checkout.

A successful command means one 375-byte guest request was captured as `exports/imu-feature-observed.bin`. Read `imu-bootstrap-diagnostic.json` for the underlying runner exit code, input and output hashes, and stop reason. The diagnostic deliberately uses a synthetic zero-feature board and may stop with a model fault; capture success is **not** boot or sensor-load success. Nothing is automatically applied to another run.

## 2. Run separately with the captured base

For a known stock 2.4 package, run from the same redacted checkout with the captured file supplied as the base. Use a different new output directory:

```sh
python3 blackwall probe-main \
  --package /path/to/stock-package.bin --package-boot \
  --board shared-experimental \
  --imu-base-fixture /path/to/new-diagnostic-output/exports/imu-feature-observed.bin \
  --virtual-seconds 30 --wall-seconds 120 \
  --device-touch-screen --precise-input-start \
  --require-main-entry --require-frame \
  --output /path/to/new-run-output
```

The base is accepted only if its SHA-256 is `16e4e9a482563c57ff82bec369464e0094d4a92140840edcaee738e201615ba7`, the hash required by the current redacted board. A capture from another firmware may differ and be rejected; do not change the expected hash to force a match. For a raw main, use `--main-image /path/to/main.bin` instead of the package arguments; add `--boot-image /path/to/boot.bin` only when testing a separately supplied bootloader. Board assumptions and firmware compatibility remain experimental. The virtual touch and UART scenario is explicitly selected by the command and does not establish unstimulated startup.

Open `/path/to/new-run-output/dashboard/index.html`. The report distinguishes observed reset, frame evidence, errors and unknowns. Its contrast-adjusted A8 preview can be switched to raw. The output contains copied firmware and guest-derived data; keep the input and results in an appropriate private location. To remove only verified reproducible input copies after a successful run, use `python3 blackwall clean-capture --capture /path/to/new-run-output --package /path/to/stock-package.bin --package-boot`. Preserve the source package, capture and report.

## 3. Run the test suite from a history-free export

Use a verified redacted source export of the same revision. The export directory must contain the three redacted board templates and have no `.git` entry. Keep the captured base outside the export. From the export directory, run:

```sh
python3 tools/test_redacted_source.py \
  --source . \
  --imu-base-fixture /path/to/new-diagnostic-output/exports/imu-feature-observed.bin
```

The runner verifies the base and reconstructed board hashes, then runs the selected tests, including the bootstrap diagnostic tests, in a temporary hydrated copy. It removes that copy afterward and leaves the export unchanged.

## Reproducing historical snapshots

The historical-source diagnostic was tested with the project's v2/v3 redacted source snapshots and stock 2.4 or Faceclaw 38. The v2 diagnostic also captured the same base hash from locally patched Faceclaw 39-derived and Glassly-derived packages; see [the additional observations](../research/p03-imu-bootstrap-two-cfw-2026-11-22.md). These are capture-only tests, not evidence of arbitrary firmware support or independent upstream builds. The diagnostic executes the supplied source as code: use a source tree and, if provided, a manifest you trust. The redacted source snapshot and manifest are currently local review artifacts, not a published download.

If you have a verified source archive, extract it into a new directory before using that directory as `--source`:

```sh
mkdir /path/to/redacted-source
tar -xzf /path/to/redacted-source.tar.gz -C /path/to/redacted-source
```

The local v3 review archive and its separately retained manifest are identified by hash in the [candidate record](../research/p03-current-redacted-candidate-2026-11-21.md). Verify an archive and its origin before extracting or executing it.

From the Blackwall checkout, provide a history-free redacted source directory, a firmware input, and a **new** output directory outside the source:

```sh
python3 tools/imu_bootstrap_diagnostic.py \
  --source /path/to/redacted-source \
  --package /path/to/firmware-package.bin \
  --output /path/to/new-diagnostic-output
```

For an unprefixed raw main image, replace `--package /path/to/firmware-package.bin` with `--main-image /path/to/main.bin`. The diagnostic starts at the main reset; it does not accept a bootloader. To verify the entire copied source tree against a separately authenticated file manifest, also pass `--source-manifest /path/to/manifest.json`. A matching manifest does not authenticate itself.

[Generic probe guide](generic-firmware-probe.md) · [Diagnostic research and limitations](../research/imu-base-bootstrap-diagnostic-2026-11-21.md)
