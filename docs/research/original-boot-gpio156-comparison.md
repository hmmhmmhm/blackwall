# Original boot comparison with matched GPIO156 input

This separate diagnostic uses the original stock 2.4 bootloader and the stock board in both lanes. It loads the exact stock 2.4 or Faceclaw 38 main and preserves the original comparison's initial virtual deadline and input readiness checks. Both lanes supply a static LOW sample for the original GPIO156 input consumer, up to five accepted 32-bit RD4 reads.

The tool verifies each main's image pin and the same 18-byte instruction fingerprint at the two original read addresses before launch. Only RD4 uses the experiment's consumer check. It requires the lane's reader PC and original caller LR, GPIO156, its RD4 bank and address, main VTOR and observed boot reset, handoff and main reset. The stock GPIO27 path, the other board addresses and the strict fallback remain in place. The guest still performs all five calls and makes the role decision. The return hooks and SRAM observation read guest state.

The retained evidence includes the initial and stopped guest image checks, original boot lineage, five accepted reads and their CPU context, original helper returns, the first GPIO value in SRAM and the original role function return. The baseline comparison distinguishes a single modeled guard boundary, a CPU fault, and an ambiguous stop with competing guard or fault records. An ambiguous stop is excluded from a successful comparison.

Use the pinned Renode Docker image and local inputs you have permission to use. Choose a new private output directory.

```sh
umask 077
python3 -B tools/compare_original_boot_gpio156.py \
  --boot "$original_stock24_boot" \
  --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota" \
  --output "$new_private_directory"

python3 -B tools/compare_original_boot_gpio156.py \
  --audit --output "$new_private_directory"
```

This diagnostic uses a modeled LOW. The physical pin level, its electrical behavior and the Master/Slave association with the two temples remain unverified.

## Observed comparison

Each lane ran once with the matched LOW hypothesis. Both reached their original main reset through the original stock bootloader and accepted five GPIO156 reads. In both lanes, the original GPIO helper returned 0 five times, the first output word in guest SRAM was 0, and the original role function returned 1.

The stock lane reproduced the baseline first complete screen at 20.703627 virtual seconds. The 576 × 288 frame matched guest SRAM and the baseline frame hash. The Faceclaw lane reached 11.3172 virtual seconds and stopped at a 32-bit read from `0x80100000` at PC `0x47132c`. The stock model's XIP guard was the only recorded guard, and neither CPU fault register was set. That stop preceded the input deadline, so the tool observed no touch injection, UART replies or first screen for Faceclaw. The XIP boundary remains in place.

The offline audit rechecked both runs from retained guest files and native logs. Regressions rejected duplicate boot contexts and classified combined CPU fault and guard evidence, separate guard hits, and repeated last-record-only guard hits as ambiguous. Earlier GPIO adapter controls also confirmed that a budget of one blocks the second sample and that an unselected input blocks the first sample.

From an independent source checkout, both retained capture paths let the tests recheck the original frame and the later boundary without running Renode.

```sh
BLACKWALL_CANDIDATE_TEST_CAPTURE="$baseline_private_capture" \
BLACKWALL_GPIO156_TEST_CAPTURE="$matched_private_capture" \
python3 -B -m unittest discover -s tests -p 'test_original_boot_*.py'
```

The mutation controls use temporary copies of the retained logs and exports.

The optional Renode unit test loads the generated stock board and model with a synthetic instruction and no firmware. It drives the real system bus from CPU context. Incorrect lineage, caller, pin and pin configuration fall through to the strict 32-bit guard and preserve the read budget. Byte, halfword and quadword reads reach their own strict paths without changing the GPIO156 adapter's last CPU context. Five subsequent 32-bit reads return LOW and increment the budget exactly once each. The sixth is rejected without consuming another sample.

```sh
BLACKWALL_RENODE_GPIO156_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_gpio156_contract.py'
```
