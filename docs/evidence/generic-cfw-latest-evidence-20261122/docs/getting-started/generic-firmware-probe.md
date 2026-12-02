# Explore a firmware image

`probe-main` runs a supplied raw G2 main image in an experimental Renode fixture and writes a private HTML report. A plausible vector and an instruction count do not prove that the firmware booted, that a frame was drawn, or that a physical device is compatible. This command does not connect to or modify glasses.

Prepare Python 3 and Docker and pull the pinned image described in the [report quickstart](emulator-report-quickstart.md). Supply an image and a new output directory outside the repository:

```sh
python3 blackwall probe-main \
  --main-image /path/to/main.bin \
  --board stock24 \
  --virtual-seconds 8 --wall-seconds 60 \
  --output /path/to/new-private-output
```

To inspect the selected input vectors and model hashes without launching Renode, omit `--output` and add `--preflight`:

```sh
python3 blackwall probe-main --main-image /path/to/main.bin --board stock24 --preflight
```

For a modified or unknown image, select an experimental board explicitly. If you have the exact reference main image for that board, include it in preflight and in the run to record the configured PC-window comparison:

```sh
python3 blackwall probe-main --main-image /path/to/candidate-main.bin \
  --board faceclaw38 --reference-main /path/to/faceclaw38-main.bin --preflight

python3 blackwall probe-main --main-image /path/to/candidate-main.bin \
  --board faceclaw38 --reference-main /path/to/faceclaw38-main.bin \
  --virtual-seconds 8 --wall-seconds 60 --output /path/to/new-private-output
```

The reference must match the selected board's pinned baseline; this example is a fixture choice, not an automatic recommendation for every custom image. If you do not have the reference, omit `--reference-main`: the run can still be attempted, but its report cannot show the reference comparison. Matching windows do not establish compatibility, and differences alone do not prove incompatibility. See [board-specific PC assumptions](#check-board-specific-pc-assumptions) for the separate check and its limits.

For an independently built local Linux ARM64 or AMD64 image, the experimental `--renode-image sha256:FULL_IMAGE_ID` option selects that exact image. The runner checks its local ID and platform and marks it unreviewed. This is not a guarantee of image contents or hardware compatibility; the default remains the pinned image. `--preflight` records the requested ID but does not check Docker availability.

Preflight checks the input and pinned model components but does not check Docker availability or certify firmware compatibility. Its compatibility result remains `unknown`. If the board template is redacted, see the [redacted source diagnostic guide](redacted-source-diagnostic.md) for the separately supplied base fixture.

Select `stock24`, `stock23`, `faceclaw38`, or `shared-experimental` as the experimental board. Omitting `--board`, or specifying `--board auto`, selects a fixture only for the exact known stock 2.4, Faceclaw 38, Faceclaw 39, and Glassly-derived main-image SHA-256 values. Unknown or modified images require a board selection explicitly. The selected fixture and its selection method are recorded in the report; selection is not a compatibility verdict. Each model has version-specific peripheral assumptions. To start at a separately supplied raw bootloader reset vector, add `--boot-image /path/to/boot.bin`. The boot fixture contains a stock 2.4-specific metadata assumption; other bootloaders and virtual boot/main pairings require independent verification.

For direct package execution, use `blackwall probe-main --package /path/to/bundle.bin --package-boot --board stock24 --output /path/to/new-output`. Omit `--package-boot` for main-reset entry or pass a separate raw `--boot-image`. The report retains the package and component hashes; temporary extraction files are removed after execution. The output itself still contains private firmware copies.

For an EVENOTA bundle, `python3 blackwall extract-main --package /path/to/bundle.bin --output /path/to/new-main.bin` verifies its component CRCs and main preamble and extracts the raw main without overwriting an existing file. Use `blackwall extract-boot --package /path/to/bundle.bin --output /path/to/new-boot.bin` to extract its boot component if required. Use the resulting files with `probe-main`; this does not authenticate the package or certify compatibility.

If a known container has a prefix, use `--main-offset 0xa0` only when that offset is known for the specific input. The tool does not identify or verify container formats or their checksums. It records the source and extracted payload hashes separately.

The report records sampled PC and virtual time, observed faults, and, when available, a captured guest frame. A workbench dashboard is written to `dashboard/index.html` when the exploratory report is available, including for a reported guest fault. The dashboard distinguishes CPU execution from boot success and labels asynchronous PC samples. Generic reports do not claim a complete pass when a frame is missing or has only format validation. When the capture source is mapped in SRAM, the paused runtime also saves that memory range; the dashboard verifies the retained bytes and hashes match. A mismatch or missing snapshot leaves provenance unverified. Exploratory frames are format-checked; a saved paused SRAM source is independently compared when available. An observed main-reset hit is not a complete boot or display result. Time limits are sampled and may overshoot; `--wall-seconds` limits host observation, while `--virtual-seconds` sets a virtual target. `--no-entry-observer` disables the main-reset hook for controlled comparisons; it does not independently prove the exact reset was reached.

The workbench checks observed reset PC, stack pointer and vector-table address against the supplied image vectors and mapping; missing or mismatched context prevents a complete pass. The report and comparison summarize main-reset entry separately from CPU execution. `observed` requires an observer hit with a matching captured PC; `not-observed` means the observer recorded no hit within that run, not that the firmware could never reach it. `observer-disabled`, `not-instrumented`, `unavailable`, and `context-mismatch` identify cases where entry was not established. Both direct main-reset and boot-reset runs now support the observer. Historical direct-main runs were not instrumented and remain labeled accordingly.

A failed or interrupted run can produce a report and a nonzero exit code. `pre-start-failure` covers input or configuration errors before execution and instrumented observer setup failures; unmarked failures remain `runner-error` or missing/invalid observation. `host-timeout`, `machine-stopped`, `model-fault`, `cpu-fault`, and `invalid-frame` have distinct meanings. Unknown or incomplete results are not passes. Both report directories and comparison outputs can contain firmware or sensitive state; keep them private.

To compare two saved results:

```sh
python3 blackwall compare-main --left /path/to/first/report.json \
  --right /path/to/second/report.json --output /path/to/new-private-comparison
```

Different firmware inputs are permitted; differing model or observation settings make behavior differences difficult to attribute. Use the same board, entry path and observation settings for a controlled comparison. See the [research notes](../research/generic-main-probe-2026-11-20.md) for current observed outcomes and limits.

### Experimental shared IOM power model

Add `--shared-iom` to `probe-main` to explicitly select the shared IOM power lifecycle. Preflight and execution records include `experimental_shared_iom` and the resulting model hashes, so comparisons can distinguish it from the default model. This profile is a virtual-model hypothesis; the Faceclaw 39 boot-to-frame research used additional virtual input and UART stimuli that `probe-main` does not automatically reproduce. Selecting the profile does not guarantee a frame, prove physical behavior, or establish firmware compatibility.

For the experimental stock 2.4 cold-boot model on the Faceclaw-family board, add `--stock24-cold-boot` alongside `--boot-image` and `--board faceclaw38`. This option requires the default RTC and controller profiles; it may be combined with `--shared-iom`. Both options are included in the report and their resulting model hashes. Other bootloaders and physical behavior remain unverified.

### Pinned first-frame scenarios

Add `--preflight` to a `blackwall frame` command to check inputs without starting the emulator; `--output` is optional for this check. The result lists what was checked, records input hashes where available, and reports compatibility as unknown. The stock check validates image hashes and the boot profile when a boot image is supplied; the Faceclaw-family check also verifies its reviewed static fixture. Neither checks container execution or proves a boot or frame.

The stock 2.4 main-reset screen scenario accepts the reviewed raw main image and writes a workbench dashboard:

```sh
python3 blackwall frame --variant stock24 --main-image /path/to/stock24-main.bin --output /path/to/new-private-output
```

Add `--boot-image /path/to/stock24-boot.bin` to use the reviewed stock 2.4 bootloader-reset-to-screen scenario instead. Both stock scenarios use virtual touch, controller and UART responses. The reset addresses and resulting guest frame are checked; the frame must match captured guest SRAM. They support only the exact reviewed stock 2.4 image pair, not arbitrary stock versions. The boot scenario reuses the existing audited runner and creates private copies of the input images and synthetic fills in its output; retain those inputs for re-auditing or restore them from matching originals and hashes.

For a raw main image with a known prefix, add `--main-offset 0xa0` using the offset for that specific file. The output records source and extracted payload hashes in `frame-input.json`. This does not identify a container format or validate its checksum; the extracted image must still pass the selected scenario's compatibility checks. Do not combine the offset with `--package`.

`blackwall frame` runs a separately reviewed, stimulus-driven scenario for one exact Faceclaw 38, Faceclaw 39, or Glassly main image. It captures the guest-generated frame and checks it against guest SRAM. This is not automatic compatibility detection for arbitrary input. The selected scenario supplies virtual touch and UART responses, and the report records the modeled assumptions.

```sh
python3 blackwall frame --variant faceclaw38 --main-image /path/to/faceclaw38-main.bin --boot-image /path/to/stock24-boot.bin --shared-iom --output /path/to/new-private-output
```

The boot image is optional: omit it and `--shared-iom` to start from the main reset vector. The shared-IOM model is an explicit experimental selection. The default display observation limit is 500 virtual milliseconds; change it with `--display-wait-ms` (100–1000). For Faceclaw 39, also supply the exact Faceclaw 38 reference with `--reference` and the pinned g2flash manifest with `--patch-json`. Glassly additionally requires Git and `--source` pointing at the pinned Glassly checkout. The audit checks exact source and instruction hashes against a previously compiled and disassembled baseline; it does not require Capstone or Clang at runtime. See the [Faceclaw 38](../research/faceclaw38-boot-frame-2026-11-20.md), [Faceclaw 39](../research/faceclaw39-frame-experiment-2026-11-20.md), and [Glassly](../research/glassly-display-profile-review-2026-11-20.md) experiment records for exact inputs and limits.

Outputs contain guest memory and may contain copies of firmware. Keep them private. A passing virtual scenario does not prove physical-device compatibility or recovery.

For Faceclaw 39, the boot-reset command is:

```sh
python3 blackwall frame --variant faceclaw39 --main-image /path/to/faceclaw39-main.bin --reference /path/to/faceclaw38-main.bin --patch-json /path/to/pinned-g2flash/patches/cfw_patches.json --boot-image /path/to/stock24-boot.bin --shared-iom --output /path/to/new-private-output
```

For a Faceclaw 39-derived candidate, use `--variant faceclaw39-candidate`, pass the exact reviewed Faceclaw 39 main as `--baseline`, and pass the modified image as `--main-image`. The reviewed Faceclaw 38 `--reference` and pinned `--patch-json` are still required. Static anchor checks do not certify candidate compatibility; the virtual run must establish its own outcome. Add `--preflight` to check the inputs without executing firmware.

For Glassly, select its pinned checkout and manifest:

```sh
python3 blackwall frame --variant glassly --main-image /path/to/glassly-main.bin --reference /path/to/faceclaw38-main.bin --source /path/to/pinned-glassly-g2flash --patch-json /path/to/pinned-glassly-g2flash/patches/cfw_patches.json --boot-image /path/to/stock24-boot.bin --shared-iom --output /path/to/new-private-output
```

Each scenario rejects an image or source that differs from its reviewed inputs. `--shared-iom` and `--boot-image` may both be omitted for the main-reset scenario.

If a frame scenario starts but cannot verify a frame, it returns a nonzero status and writes `index.html` with the collected failure category, last observed stage, reset-entry observations when available, and a link to the retained log. Host timeouts and runner failures are reported separately. A failure report is diagnostic evidence, not a frame or boot pass; rejected input before a run does not create an output directory.

### Check the boot fixture assumption

`python3 blackwall check-boot --reference /path/to/stock24-boot.bin --boot-image /path/to/candidate-boot.bin` checks the candidate against the stock 2.4 marker-read PC window used by the generic boot model. It prints both reset vectors and the input hashes. Exit 0 means this one window matches, exit 1 means it differs or is outside the candidate, and exit 2 indicates invalid input. All results remain compatibility `unknown`; this is neither a complete bootloader audit nor physical validation.

The generic runner enables the boot marker response only for the exact reviewed stock 2.4 boot image, or the exact reviewed stock 2.3.2.14 boot image with the shared experimental board. For other boot hashes the marker consumer is disabled and reported as `disabled-unreviewed`; unsupported reads can stop the modeled run. A matching static window does not automatically enable the response or prove that the image is incompatible.

### Check board-specific PC assumptions

Before an exploratory run, compare the candidate with the exact reference main image for the selected board:

```sh
python3 blackwall check-board --board faceclaw38 --reference /path/to/faceclaw38-main.bin --main-image /path/to/candidate-main.bin
```

The command verifies the board model and reference hashes, then compares 32-byte windows at main-image PC properties declared in that board. Use the stock 2.3 or stock 2.4 reference with `--board stock23` or `--board stock24` respectively. `--main-offset` accepts an explicit prefix offset. Exit code 1 indicates one or more differing or out-of-image windows; exit code 2 indicates invalid inputs or reference. Exit code 0 means only that these selected windows match. It does not establish compatibility: all results report `compatibility: unknown`, and model-code assumptions, bootloader PCs, RAM bindings and other runtime dependencies remain outside this check. See the [board anchor audit](../research/board-anchor-preflight-2026-11-20.md).

To retain the same comparison in a `probe-main` report, pass `--reference-main /path/to/reference-main.bin` with the selected board. The report also summarizes changed, added, and removed bytes across the entire main payload, including offsets and mapped addresses for up to 64 contiguous ranges. When the list is truncated and the image has an added or removed tail, the tail occupies the last displayed slot. The report gives the total range count and whether the list was truncated. These ranges can include code or data; the comparison does not classify or expose their contents. The comparison is advisory: differences are recorded and do not prevent a candidate run. An invalid reference or an input that changes during inspection is rejected. The report records hashes and comparison results, not the reference firmware bytes.

For repeated offline comparisons, create a fingerprint once from the pinned reference, then retain that JSON locally:

```sh
python3 tools/board_anchor_fingerprint.py create --board faceclaw38 \
  --reference /path/to/faceclaw38-main.bin > /path/to/faceclaw38-fingerprint.json
python3 tools/board_anchor_fingerprint.py compare \
  --fingerprint /path/to/faceclaw38-fingerprint.json \
  --main-image /path/to/candidate-main.bin
```

The fingerprint contains the board and reference identities and SHA-256 hashes of the selected 32-byte windows, not their bytes. Keep it trusted: comparison checks its structure and model identity but cannot authenticate its contents. A model change requires a new fingerprint. To include this static comparison in a preflight or run report, use `probe-main --reference-fingerprint /path/to/faceclaw38-fingerprint.json` with the corresponding board instead of `--reference-main`. The fingerprint comparison does not compute whole-image changed ranges or establish compatibility; the recorded model is the baseline board, before runtime modifications.

### Workbench dashboard from a frame capture

`blackwall frame` automatically creates `dashboard/index.html` inside its private output after a successful capture. After execution starts, the stock scenario creates a diagnostic dashboard for runner and capture-validation failures, preserving the nonzero exit status. Faceclaw and Glassly also produce a failure dashboard when the required evidence exists. Inputs rejected before capture do not produce an output directory. To render a retained Faceclaw or Glassly capture again in a separate directory:

```sh
python3 blackwall frame-report --capture /path/to/frame-output --output /path/to/new-private-dashboard
```

For a successful capture, the converter checks the framebuffer hash, guest SRAM bytes, PNG and recorded reset entries before copying the image. The timeline contains only recorded trace timestamps; boot/main entry records without times are labeled accordingly. The last framebuffer time is the final capture time, not the first-draw time. UART transfers without timestamps appear in Tools rather than being placed at invented times. A failure capture shows its reported stage without displaying a frame. PCB locations are approximate and modeled activity is not physical hardware evidence.

The HTML, CSS, icons and PCB model files are copied to the dashboard directory. The existing 3D viewer script is loaded from jsDelivr, so viewing the 3D models currently requires access to that CDN. The report directory can contain captured application data; keep it private. Open `index.html` in a browser or serve this directory from localhost.
