# Original Faceclaw boot HCI reply payload

This experiment follows the [reply-ready comparison](original-boot-hci-reply-ready-diagnosis.md).
The original initial-event and command-reply paths use the same GPIO load
at Faceclaw PC `0x54a388`. The generated candidate keeps its existing
initial-event gate and adds a separate one-read gate for the command
reply. The gate checks the original saved caller, header descriptor,
qualified reset, earlier reply-ready HIGH, completed second header, and
seven ordered original CS writes. The live peer must be
`ReplyPayloadReady` with known LOW CS, a quiescent SPI FIFO, the matching
15-byte reply header, and no received reply or pending event.

The existing GPIO and SPI models serve the request. The observer records a
receive digest only after the original guest SPI function returns
success and the model reports a completed payload. Preflight checks the
pinned firmware windows, Thumb instruction boundaries and wrapper caller.
The stock inputs and board PCs retain their existing values.

## Observation

The fresh stock lane reproduced the retained first frame at 20.703627
virtual seconds. The first candidate setup loaded the original images
but stopped before guest execution because the passive event observer
registered the shared post-load PC twice. That attempt remains preserved.
The corrected candidate reuses the existing event point and the audited
stock capture.

The candidate's original reply-payload load returned `0x00200000` and
advanced the GPIO sample count from 68 to 69. The original receive
function returned success, with one new completed SPI transfer and 15
additional exchanged bytes. Guest SRAM contained the same 15-byte
synthetic response at the receive return and at the subsequent stop.
After the original CS release, the model reported `Consumed` with three
headers, three payloads, three frames and 19 total received payload
bytes, including the earlier four-byte event.

The next sole strict guard was the 32-bit GPIO117 idle read at
`0x54a408`, address `0x40010410`, at 11.6532 virtual seconds. No competing
guard, CPU fault or dropped event appeared. The candidate did not reach
a first frame.

These results depend on the earlier invalid XIP font input, virtual GPIO
and reset behavior, synthetic IOM6 retention representative, and modeled
EM9305 peer. The response bytes remain in private evidence. Actual
controller replies, timing and trim data remain unverified.

## Reproduction and audit

Use pinned local inputs and a new private directory outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_reply_payload.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --write-ready-reference "$write_ready_capture" --write-confirm-reference "$write_confirm_capture" \
  --reply-ready-reference "$reply_ready_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"
```

Replace the three firmware arguments with `--audit` to verify saved data
without starting the emulator.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_REPLY_PAYLOAD_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_reply_payload_boot_contract.py'
```
