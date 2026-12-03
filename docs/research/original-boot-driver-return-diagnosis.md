# Original EM9305 driver return and force-DFU decision

This observation-only comparison starts from the pinned original boot. It
uses the preceding HCI version reply contract through `0x549f08` and then
observes the original driver return. The experiment installs a separate
halt before the instruction at `0x4c9706`. An existing guard, CPU fault, or
watchdog may stop it earlier. The candidate receives no later host touch or
UART input. The board, strict MMIO handlers, default execution and watchdog
budgets remain as before.

The original path writes a zero byte via the store at `0x54ae28`, returns
from the driver to `0x4c96a8`, and checks the reset status before and after
a delay. The status word at `0x200774b0` and the version word at
`0x200774ac` are separate. The observed pre-store registers and consecutive
post-store instruction distinguish the original store from an unchanged
zero in SRAM. The decision requires a matching original caller and stack witness,
original return, both status checks, and the exact clean terminal stop.
If the force-DFU store executes, its original PC, address and value
must agree with the status decision.

The offline audit compares the version checkpoint with the prior
transaction evidence from this same run. The original version-reply
audit still requires a native halt at its own terminal. The separately
saved stock frame and earlier version-reply capture are re-audited.
The configuration retains the preceding synthetic version response,
GPIO/reset inputs, missing-font diagnosis, and IOM6 retention behavior.
Physical device behavior and any later initialization or DFU execution
are outside this observation.

The first attempt stopped exporting before the terminal artifacts were
written. The candidate's generated initial timer setup does not define
the generic runtime's `reason` variable until after the wire stage.
The observer tried to read that name earlier. The generated assignment now
uses the candidate runner's saved timer and CPU state. The original
candidate stop in the failed attempt was not recoverable. The correction
changed one export line in the generated runtime and retained the same
observer, guest inputs, and model.

To audit an existing capture locally, use the two private directories.

```sh
python3 tools/compare_original_boot_driver_return.py --audit \
  --reference "$VERSION_REPLY_CAPTURE" \
  --output "$DRIVER_RETURN_CAPTURE"
```

Omitting `--audit` creates a new private output and runs one candidate
with the same audited stock baseline.

## Retained native observation

The corrected candidate reached the caller decision without a guard, CPU
fault, dropped observation, or external input. The same execution observed
the version checkpoint, the original zero-byte store and driver return, a
delay call and return, two zero reset-status results, and the branch that
skips the force-DFU store. Raw terminal CPU registers and SRAM corroborate
the final observer record. The native delay call returned. This experiment
did not trace which internal delay or ROM branch executed.

The terminal instruction count was 116579377. The terminal hook recorded
11.657937700 virtual seconds, while the synchronized machine snapshot
recorded 12.037600000 virtual seconds. Within this same run, the earlier
version checkpoint hook recorded 11.655503000 virtual seconds. These
timestamps come from distinct observations. The earlier, separately
halted version-only run had its own machine synchronization time.

The stock first frame re-audited at 20.703627 virtual seconds. The first
failed candidate and the corrected candidate were preserved separately.
