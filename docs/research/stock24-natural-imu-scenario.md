# Stock 2.4 natural IMU input scenario

The `imu-stock` scenario runs two fresh stock 2.4 boots from the original bootloader reset through the first complete virtual screen. It checks the natural sensor-ready state before the input lane enqueues any samples.

The fresh scenario and saved-pair audit require a host Python with `os.getuid()` support so the workflow can verify POSIX owner identity and private directory permissions. Native Windows is currently unsupported for these two commands; they fail before creating output or extracting the volume. This check does not establish platform support for other Blackwall commands.

## Run

Prepare a dedicated Blackwall volume with the pinned stock 2.4 bootloader and main image. Then run:

```sh
python3 blackwall report \
  --volume <prepared-stock-volume> \
  --scenario imu-stock \
  --output <new-private-directory>
```

The command runs the input lane first, then the no-input control. Each lane starts a new Renode process from the same volume and uses the same approved GPIO38/IRQ57 wiring. The IMU scenario derives a private copy of the stock runtime and advances initial guest execution by 20.0875 virtual seconds before attempting touch. That endpoint comes from the first successful input capture. The initial virtual interval uses Renode's scheduler and the Docker runner retains its 420-second wall-clock watchdog. The stock runtime file and the touch, UART, and first-screen checks retain their existing behavior. A separate continuation starts after the original screen capture.

If you omit `--output`, Blackwall creates an owner-only directory under the system temporary directory. Use `--serve --port 8765` to serve the report directory on localhost once both lanes and the paired audit pass.

The input lane requires the original main to establish gate `0x200774f4=1`, an empty sample ring at `0x20066640`, a ready 32-byte FIFO, watermark 10, pin configuration `0x93`, and active-high INT1 configuration before enqueue. If a gate differs, the run stops before input and preserves its evidence. The control lane checks the same conditions before observing its window.

After readiness, the input lane enqueues ten 32-byte virtual device frames. The control lane enqueues none. Both run twenty 5 ms virtual slices. The scenario does not seed guest CPU registers, alter guest memory, invoke an inserted guest function, or force a caller or task state.

## Audit

The lane audits independently recheck the original boot evidence, stock image pins, derivation of the approved sensor wiring, native IMU log record, and the raw SRAM captured before enqueue, after enqueue, and after the observation window. The audit links the first IMU observation to the original screen stop using the CPU state and full SRAM snapshot. The input checks require ten accepted and consumed FIFO packets, one GPIO38 edge and IRQ-context callback, the original consumer/parser trace, four FIFO transactions, 324 raw FIFO bytes, a cleared threshold, and no fault or guard access. The audit also checks the shape, address, and order of the guest trace and every 5 ms sample. The control checks require no FIFO consumption or ring change.

The paired audit requires both original boot audits to pass, identical stock assets and wiring, the same observation settings, natural readiness in both lanes, and exactly 100 ms of observation per lane. `execution_passed` records whether the owned Renode process exited successfully. `passed` records whether the evidence satisfied the semantic checks.

The paired audit saves its lane reports in its own directory and preserves the reports generated during the live run. The private report contains a summary only. Raw captures and firmware remain in the private output tree and are not copied into the report. The report has no external scripts or network connections.

To re-audit an existing pair without starting Renode, point the command at its `run/pair` directory and choose a new output directory directly inside that pair:

```sh
python3 -B blackwall imu-stock-audit \
  --pair "$HOME/Library/Application Support/Blackwall/<run>/run/pair" \
  --output "$HOME/Library/Application Support/Blackwall/<run>/run/pair/independent-audit-again"
```

The command reads `input/capture` and `control/capture` in place and writes the usual `input-audit.json`, `control-audit.json`, `imu-paired-audit.json`, and lane boot-audit directories under the new output directory. Keep the enclosing private run workspace, because the saved manifests point to the pinned boot, main, SRAM, and ITCM inputs there. The pair and enclosing workspace must be owner-private and outside the repository. Captures and referenced inputs must be regular files only and stay within the 64 MiB per-file and 512 MiB combined capture limits. The command rejects references outside the workspace, symlinks, special files, and an existing output path before auditing. Exit status is `0` for a passing audit, `1` when the saved audit reports semantic failure (the JSON is retained), and `2` for invalid paths or an audit error. The command never runs or changes the captured emulator inputs.

## Verified run

On 2026-12-03, a fresh run with the fixed initial stop completed both lanes and all nine paired audit checks. Both machines stopped at exactly 20.0875 virtual seconds for the original touch step. At 20.703627 virtual seconds, both reached the original first-screen checkpoint with gate 1, an empty ring, and the FIFO ready. Over the following 100 ms, the input lane consumed ten packets and the control lane consumed none. The control ring remained empty. Both windows ended without CPU, memory-policy, system-control, GPU, or protected-guard faults.

Two further fresh input/control pairs were run on 2026-12-03 using a newly prepared, dedicated volume with the current stock profile. Each pair passed all ten paired checks and a separately rerun audit. In both pairs, touch occurred at 20.0875 virtual seconds and the first-screen checkpoint at 20.703627 seconds. Each input lane consumed ten packets and read 324 FIFO bytes; neither control consumed a packet. Both observed 100 ms windows. These repetitions use the same pinned virtual profile and are not independent physical measurements. An older volume with different model metadata was rejected before the emulator started and was left unchanged; see [volume recovery](../architecture/docker-volume-workflow.md).

An earlier run using wall-clock polling reached its touch step at 20.2482035 virtual seconds. The original guest then emitted an additional channel 4 UART request during the first 5 ms, so the strict touch exchange stopped before the first screen and no IMU packets were enqueued.

This result is bounded virtual evidence for one stock 2.4 profile. It does not establish physical sensor timing or units, numerical sensor-fusion accuracy, actual Boot ROM execution, or physical-device behavior. It does not replace or amend the broader sensor acceptance record.
