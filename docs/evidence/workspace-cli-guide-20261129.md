# Workspace CLI guide snapshot

This document preserves the extended CLI guidance from the local working-tree
README as observed on 2026-11-29. It is historical review material: several
commands and linked guides are not present in this review branch. Do not treat
these examples as verified instructions for the current checkout. The original
working-tree README remains in place and has SHA-256 `15abf4e078414ba9734a731e04d21f4db890c85d74494512a2b93fd01ac52865`.

Relative links were adjusted for this document. Links to files absent from this
snapshot are identified in the text. The original guide described virtual runs
with user-supplied inputs; it did not establish physical-device compatibility.

## Run directly from EVENOTA

```sh
python3 blackwall probe-main --package /path/to/firmware.bin --package-boot --board stock24 --virtual-seconds 12 --output /path/to/new-private-output
```

`--package-boot` selects the boot component from the same bundle. Omit it to start at the main reset, or provide a separate raw `--boot-image`. The emulator verifies the bundle before execution and removes its temporary extraction files; the run output contains private firmware copies. The selected board and boot fixture remain experimental.

## Extract a main image from EVENOTA

If your input is an EVENOTA bundle, extract its validated main component to a new private file before using the emulator:

```sh
python3 blackwall extract-main --package /path/to/firmware.bin --output /path/to/new-main.bin
python3 blackwall extract-boot --package /path/to/firmware.bin --output /path/to/new-boot.bin
python3 blackwall probe-main --main-image /path/to/new-main.bin --boot-image /path/to/new-boot.bin --board stock24 --preflight
```

The extractors check component CRCs and vectors for the emulated memory map, and print the source and output hashes. Main extraction additionally checks and removes its 32-byte preamble. It never overwrites an existing file. CRC validation does not authenticate the package or establish compatibility.

## Explore another main image

To inspect a raw main image using an experimental board fixture, select the closest known family. The example uses explicit synthetic RTC and controller responses. The output records the input and model hashes, sampled execution, device-model faults, and any captured virtual frame.

```sh
python3 blackwall probe-main --board faceclaw38 --rtc-profile independent-weekday --controller-profile startup-version --main-image /path/to/main.bin --output /path/to/new-private-output
```

For an invalid image or a configuration error before execution, the command returns a nonzero exit code and creates a failure dashboard in the new output directory when possible. No firmware copy is made in that case.

Choose `stock23`, `stock24`, `faceclaw38`, or `shared-experimental` with `--board`. The raw image must have a plausible G2 main vector table at the mapped main address. A model fault can reflect an unsupported fixture or an incompatible image; it is not a physical-device test. Keep outputs private because they include a copy of the image. See the generic firmware probe guide (linked guide not included in this review snapshot) and exploratory run notes (linked guide not included in this review snapshot).

For an opt-in shared virtual board, inspect the input and generate a screen report:

```sh
python3 blackwall check-shared-board --main-image /path/to/main.bin
python3 blackwall probe-main --board shared-experimental --main-image /path/to/main.bin \
  --boot-image /path/to/boot.bin --virtual-seconds 30 --wall-seconds 120 \
  --device-touch-screen --precise-input-start --require-frame --output /path/to/new-private-output
```

Omit `--boot-image` to start from main reset. The inspection reports selected static observations with compatibility `unknown`; it cannot establish boot or hardware compatibility. See shared-board inputs, tested images and limits (linked guide not included in this review snapshot).

If `--board` is omitted, the runner selects a fixture only for an exact reviewed main-image hash. Other images require an explicit `--board` selection for exploration; the report still marks compatibility unknown.

For the exact stock 2.4, Faceclaw 38, Faceclaw 39, and Glassly-derived images in the test matrix, `--board auto` selects the previously exercised fixture by the main image's SHA-256. Unknown or modified images require an explicit board selection; they can still be explored. This selection does not identify the bootloader or guarantee compatibility.

For a modified image, optionally include a matching unmodified reference in the report:

```sh
python3 blackwall probe-main --main-image /path/to/custom-main.bin \
  --reference-main /path/to/reference-main.bin --board faceclaw38 \
  --virtual-seconds 8 --output /path/to/new-private-output
```

The reference check compares selected board-specific instruction windows. Differences are reported without blocking the run, and matching windows do not prove the rest of the firmware is compatible.

For `--board shared-experimental`, `--reference-main` accepts the reviewed stock 2.4 main image. The resulting fixed-address window comparison complements the shared board's signature inspection; differences may reflect relocated code and do not by themselves prove incompatibility.

To use a different IMU feature fixture, add `--imu-feature-fixture /path/to/feature.bin` to `probe-main`. The file must contain exactly 375 raw bytes. Without the option, the selected board's existing fixture is used. Reports record the fixture source and SHA-256; selecting a fixture does not establish firmware or hardware compatibility. The generated board in the private output includes those bytes.

If a board template has been distributed with its base feature field explicitly redacted, supply the exact original 375-byte base with `--imu-base-fixture /path/to/base.bin`. The template is reconstructed in memory and must match the pinned original board hash. This base file is separate from `--imu-feature-fixture`, which can then select a different experimental fixture. The same base option is supported by `check-board` and `check-shared-board`. The standard unredacted board continues to work without the option.

For an experimental capture-to-run workflow with a redacted source tree, see the redacted source diagnostic guide (linked guide not included in this review snapshot). The source snapshot is currently a local review artifact.

For a history-free redacted source directory, run its related tests using a disposable reconstructed copy:

```sh
python3 tools/test_redacted_source.py --source /path/to/redacted-source \
  --imu-base-fixture /path/to/base.bin
```

The command checks the base and board hashes, runs the tests in a temporary copy, and removes that copy afterward. It does not alter the redacted source. The results describe tests in the reconstructed copy, not a test suite run directly against the redacted templates.

`python3 blackwall check-imu-loader --main-image /path/to/main.bin` searches for a known IMU write-function prefix by hash. It reports missing, unique or ambiguous aligned matches without executing firmware. A match does not prove the function is reached or compatible, and this command does not automatically enable an observer.

To observe a feature write in a virtual run, explicitly select the experimental shared board and observer:

```sh
python3 blackwall probe-main --main-image /path/to/main.bin --board shared-experimental \
  --observe-imu-feature --virtual-seconds 12 --wall-seconds 120 --output /path/to/new-private-output
```

The observer is enabled only when the known function prefix has one aligned match. If exactly one matching guest request is observed, `exports/imu-feature-observed.bin` contains the 375 requested bytes; `report.json` records the result and digest. The observed bytes are not automatically applied. To try them in a separate run, pass that file with `--imu-feature-fixture`. Keep the capture private: it can contain firmware-derived data. Observation does not establish real IMU behavior or compatibility, and instrumentation may affect execution.

The CLI warns if the capture is missing or its recorded hash does not match the file. Add `--require-imu-feature` alongside `--observe-imu-feature` to return a nonzero status in that case. A successful execution alone does not guarantee that the guest reached the observed function.

The generic dashboard separately reports whether instructions ran and whether main reset was observed. It marks the result incomplete if no frame is present or the frame has not been matched to a paused guest SRAM snapshot. Reaching an observation limit without a main-reset observation is not displayed as a passing main-entry result. The `probe-main` exit code reports completion of the exploratory execution, not proof of boot; inspect the dashboard for entry and frame results.

For automation, add `--require-main-entry` to return a nonzero exit code unless the observed main reset PC, stack, and vector table match the supplied image. When a boot image is supplied, boot reset context and its order before main reset must also be observed. The dashboard is still generated if this requirement is not met. This check does not establish a completed boot or screen output.

Use `--require-frame` to require the same entry checks and a captured frame that matches the paused guest SRAM snapshot. A missing or unverified frame returns a nonzero exit code with the dashboard retained. The generic probe does not automatically supply the virtual input used by the separate `frame` scenarios.

For an explicit experimental virtual touch and UART screen scenario, use:

```sh
python3 blackwall probe-main --main-image /path/to/main.bin --board faceclaw38 \
  --rtc-profile independent-weekday --controller-profile startup-version \
  --controller-version-limit 2 --virtual-seconds 20 --wall-seconds 90 \
  --device-touch-screen --require-frame --output /path/to/new-private-output
```

This scenario checks device readiness and UART framing, injects virtual touch and modeled replies, and applies a functional 167 MIPS cadence. The dashboard shows captured packets with unavailable timestamps labeled accordingly. It has been exercised with Faceclaw 39; other images and models may fail and retain diagnostic reports. To start the experimental virtual boot pairing instead, add `--boot-image /path/to/stock24-boot.bin --stock24-cold-boot --shared-iom`. The explicitly selected `--rtc-profile independent-weekday` allows modeled RTC counter writes; the default RTC profile keeps those writes disabled. The selected controller profile supplies a bounded virtual version response. These are virtual fixtures, not physical compatibility checks.

Add `--precise-input-start` to use a one-shot virtual timer for the touch scenario. It requires `--device-touch-screen` and `--virtual-seconds`, checks that the timer and input both reach the exact requested virtual time, and records the timer model hash. An earlier host limit, machine fault or unready input remains a failure. Matching input times do not prove identical CPU or device state.

The scenario records the first completed frame and the first nonuniform frame at the modeled device boundary, checking each against a separate guest-memory read. The dashboard displays the first nonuniform frame. Multiple packing submissions in a single observed batch make the first-frame sequence ambiguous and cause validation to fail.

Compare the first detailed frames from two retained generic captures:

```sh
python3 blackwall compare-first-frame --left /path/to/baseline --right /path/to/candidate \
  --expect different --output /path/to/new-comparison
```

The comparison verifies retained model, scenario and frame evidence, checks recorded settings, virtual packets and exact input start time, and writes a pixel difference image. `--expect equal` is also available. Different or missing input times and different settings make the expectation inconclusive.

When the optional IMU observer is used, its recorded configuration is also compared. Different selected observer locations make the expectation inconclusive even when the captured pixel values happen to match.

To remove reproducible input copies and deterministic memory fills from a completed generic capture while retaining its report and frames:

```sh
python3 blackwall clean-capture --capture /path/to/capture \
  --main-image /path/to/original-main.bin --boot-image /path/to/original-boot.bin
```

The command requires `rg` (ripgrep), checks the original hashes and process journal, and refuses captures whose directory name appears literally in project documents or code. It writes a cleanup journal and records disk free space before and after removal. Omit `--boot-image` to preserve the boot copy. Literal scanning cannot discover dynamically constructed references; review any other dependencies before cleanup.

If the original input was an EVENOTA bundle, provide it directly instead of separately extracting both images:

```sh
python3 blackwall clean-capture --capture /path/to/capture \
  --package /path/to/firmware.bin --package-boot
```

Omit `--package-boot` to keep the captured boot copy, or supply a separate `--boot-image` when it came from elsewhere. Extracted files are temporary; the same original-image hash checks apply.

To reconstruct a report from a cleaned capture, supply the same original main image and, if its copy was removed, the original boot image:

```sh
python3 blackwall recover-main --capture /path/to/capture --output /path/to/new-report \
  --main-image /path/to/original-main.bin --boot-image /path/to/original-boot.bin
```

Recovery verifies the cleanup record and original hashes, checks deterministic fill hashes without recreating the files, and leaves the capture unchanged. It reconstructs the report from recorded observations; it does not rerun firmware. The recovered report retains the validated model files needed for `compare-first-frame`; its board file can contain the IMU fixture and should remain private.

For a capture made from a bundle, replace the raw image options with `--package /path/to/firmware.bin --package-boot` to recover using the bundle's main and boot components. A supplied package whose extracted components do not match the capture is rejected.

If the original report recorded an IMU feature capture, recovery checks the retained file against its recorded digest. The recovery metadata says whether that digest was available; this consistency check is not a cryptographic signature.

To compare a boot image against the stock 2.4 marker-read assumption before a virtual run:

```sh
python3 blackwall check-boot --reference /path/to/stock24-boot.bin --boot-image /path/to/candidate-boot.bin
```

This checks one modeled PC window and reports reset-vector differences. A match does not establish compatibility; a difference identifies an assumption to investigate.

For a separate bootloader-to-main experiment, pass `--boot-image /path/to/raw-boot.bin` with the selected board. This starts at the supplied boot reset vector and records whether the supplied main reset address was observed; a hit alone does not prove a complete boot. The boot fixture includes a stock 2.4-specific marker-read assumption, so other bootloader revisions are unverified.

If a file contains a prefix before the raw main image, provide the known byte offset explicitly, for example `--main-offset 0xa0`. The command uses the bytes from that offset to the end and records hashes for both the input file and extracted payload. It does not validate the prefix or establish the integrity of a firmware package.

Compare two saved `report.json` files:

```sh
python3 blackwall compare-main --left /path/to/first/report.json --right /path/to/second/report.json --output /path/to/new-private-comparison
```

Use `--virtual-seconds 3 --wall-seconds 30` on both runs to request a three-second virtual observation with a 30-second host limit. Stops are sampled and can overshoot the target; the actual virtual ticks are recorded. The comparison identifies differing model and observation settings. Samples are asynchronous observations, not a complete event trace, performance benchmark, or boot certification.

## First-frame firmware scenarios

Run the reviewed stock 2.4 boot-to-screen scenario directly from an EVENOTA bundle:

```sh
python3 blackwall frame --variant stock24 --package /path/to/firmware.bin --package-boot --output /path/to/new-private-output
```

This scenario uses virtual touch and UART responses and requires the exact reviewed stock images inside the bundle. Omit `--package-boot` to start at main reset instead. For the reviewed Faceclaw 38 main bundle, use `--variant faceclaw38 --package /path/to/faceclaw.bin --boot-image /path/to/stock24-boot.bin --shared-iom` to test the explicitly modeled virtual combination. The temporary extraction is removed after execution; output captures may contain private firmware and memory data.

The `frame` command runs a pinned stock 2.4, Faceclaw 38, Faceclaw 39, or Glassly virtual touch and UART scenario and checks the captured frame against guest SRAM. It can also try a modified image against the Faceclaw 38 reference-family fixture after checking the reference, vectors, and modeled code anchors. These checks do not establish compatibility. To try a modified reference-family main image:

```sh
python3 blackwall frame --variant reference-candidate --reference /path/to/faceclaw38-main.bin --main-image /path/to/candidate-main.bin --output /path/to/new-private-output
```

The candidate must retain the reference layout, reset vectors, parser boundary and checked fixture anchors. The scenario uses virtual touch and UART responses; success or failure applies only to that run. Output contains a firmware copy. Use `--startup-wait-seconds 5` to shorten the host-side wait for the modeled startup hold when investigating a failure. A shorter limit can stop a slow but otherwise valid run; the actual setting and captured CPU checkpoint are retained in its output.

To run stock 2.4 from its main reset:

```sh
python3 blackwall frame --variant stock24 --main-image /path/to/stock24-main.bin --output /path/to/new-private-output
```

Add `--boot-image /path/to/stock24-boot.bin` to start the reviewed stock scenario at the bootloader reset instead. The command stores private input copies in its output for verification.

For Faceclaw 38, provide the reviewed main image and optionally a stock 2.4 boot image:

```sh
python3 blackwall frame --variant faceclaw38 --main-image /path/to/faceclaw38-main.bin --boot-image /path/to/stock24-boot.bin --shared-iom --output /path/to/new-private-output
```

Faceclaw 39 and Glassly require their pinned reference and patch manifest; Glassly also requires its pinned source checkout. See the first-frame scenario guide (linked guide not included in this review snapshot). These scenarios use virtual input and do not establish physical compatibility.

The command creates the workbench dashboard at `new-private-output/dashboard/index.html` after a successful capture. After execution starts, the stock scenario also creates a diagnostic dashboard on runner or capture-validation failure. Faceclaw and Glassly can create a failure dashboard when sufficient evidence is available. A failed scenario returns a nonzero exit status. To render a retained Faceclaw or Glassly capture again in a separate directory:

```sh
python3 blackwall frame-report --capture /path/to/frame-output --output /path/to/new-private-dashboard
```

The dashboard uses recorded timestamps and labels untimed data; its 3D viewer currently loads from a CDN.

Compare two retained Faceclaw-family frame captures:

```sh
python3 blackwall compare-frame --left /path/to/first-capture --right /path/to/second-capture --output /path/to/new-comparison
```

Add `--expect equal` or `--expect different` to make the command return a failing exit code when the pixel expectation is not met, a frame is missing, or recorded conditions differ. The report records the outcome and the comparison limits.

When both frames are available, the comparison also includes a difference image: white pixels mark positions whose values changed.

For experimental Faceclaw-family runs, `--renode-image sha256:FULL_IMAGE_ID` selects a local immutable Linux ARM64 or AMD64 container. The report labels non-default images unreviewed. On slower hosts, `--startup-wait-seconds 240` can increase the modeled startup hold wait; the default is 120 seconds and the maximum is 600. The stock 2.4 frame scenario remains pinned to its reviewed image; a native AMD64 host or Windows has not yet been tested.

To check whether Docker can start a selected local image before using it, run `python3 blackwall environment --renode-image sha256:FULL_IMAGE_ID`. This checks image identity, platform, container startup and the Renode version; it does not execute firmware.

For Faceclaw-family frame runs, optional `--observe-pc 0xADDRESS --observe-after-pc 0xADDRESS` records two ordered instruction-address observations without writing guest registers. The report checks declared model, boot, runtime and scenario settings before comparing captured pixels. Changed settings are flagged; matching settings and pixels do not prove that modified code executed or that firmware behavior is equivalent.
