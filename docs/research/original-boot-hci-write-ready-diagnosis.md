# Original Faceclaw boot HCI write readiness

The opt-in comparison extends the [idle-ready experiment](original-boot-hci-idle-diagnosis.md).
It changes the generated candidate board's write reader from the stock PC
`0x501676` to the Faceclaw PC `0x549fce`. The stock inputs, baseline profiles
and later write-confirmation PC remain unchanged. The pinned instruction window
covers the word load, bit-21 extraction, polling branch and separate confirmation
load. Preflight checks the window hash, each instruction's bytes and width, and
all three observer locations before the guest starts.

The adapter delegates a single word read to the existing virtual controller.
It checks the CPU and initial caller, original nine-byte guest command hash,
qualified reset and pin configuration, earlier accepted idle LOW, two eligible
IOM6 retention reads and the fourth committed CS event. The live peer must be
in `WriteHeaderReady` with known LOW CS, one consumed RX frame, four received
bytes and no previous write header, accepted command, reply, abort or pending
event. A rejected access reaches the existing strict guard and consumes no
read budget. The experiment supplies no new bytes or controller state.
The command bytes and synthetic RX bytes stay in the private capture.

The diagnostics leading to this point include invalid font magic, a modeled
GPIO27 startup read, a synthetic IOM6 retention representative, and the
virtual EM9305 reset and HCI peer. These results do not establish physical
controller readiness, signal timing, external trim contents or font behavior.

## Observation

The fresh stock lane reproduced its retained frame at 20.703627 virtual
seconds. The first candidate launch observed the eligible live peer and
advanced to the distinct confirmation read. Its audit failed because the
post-load hook targeted the middle of the Thumb-2 bit-extraction instruction,
so the exact GPIO word was absent. That capture and its failed audit remain
intact.

The corrected candidate used the same firmware, board and prior stock lane.
The original read returned `0x00200000` and reached the separate confirmation
reader at `0x549fdc`. The model sample count advanced from 64 to 65 and the
peer remained in `WriteHeaderReady` with known LOW CS and no command traffic.
The sole strict guard stopped the 32-bit GPIO117 confirmation read at
`0x40010410` at 11.6519 virtual seconds. No CPU fault or dropped event appeared,
and Faceclaw did not reach a first frame.

## Audit

Run with the pinned local firmware and private references from the preceding
comparisons. Use a new private output directory outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_write_ready.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --output "$new_private_output" --boot "$original_stock24_boot" \
  --stock-main "$original_stock24_main" --package "$faceclaw38_evenota"
```

For an offline audit, replace the three firmware arguments with `--audit`.
The audit checks the saved log, native events, stopped SRAM, pinned source
and firmware, the stock frame and monotonic virtual time. Two eligible IOM6
epochs follow from the pinned one-per-disable policy and separate observed
call/read/store/return pairs. The second exact epoch number and individual
read sample remain unobserved.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_WRITE_READY_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_write_ready_boot_contract.py'
```
