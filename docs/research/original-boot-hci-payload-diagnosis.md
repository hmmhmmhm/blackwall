# Original boot and the Faceclaw HCI payload-ready GPIO check

This diagnostic continues the [header readiness comparison](original-boot-hci-header-diagnosis.md). The stock lane retains the original inputs and previously verified scripts. The generated Faceclaw board changes the payload reader from stock `0x501a30` to Faceclaw `0x54a388`. Both original reader windows have the same 16-byte hash.

At that candidate PC, a private adapter requires the pinned Cortex-M PC, VTOR, R8, stack, caller, pad setting, qualified reset, prior boot and header lineage, and the peer's existing `PayloadReady` phase. It also requires a committed LOW chip select, one completed header with two transferred bytes, a drained SPI receive FIFO, the matching header word in the original guest stack, and zero consumed payload bytes. The adapter delegates the single successful GPIO read to the existing model. Rejected accesses remain strict. The payload receiver and the other HCI input PCs are unchanged.

The header and the peer's four-byte response are synthetic virtual fixtures. The payload GPIO read samples readiness without consuming the response or changing SPI peer position, and the original firmware later requests and receives the response through the existing SPI model. The physical chip, response and timing remain unverified.

## Observation

The first candidate did not boot because the generated C# referenced a machine field unavailable on the GPIO owner. Its compile failure is preserved. The correction uses the adapter's existing machine and CPU references. The initial stock lane was independently audited and reused, and the corrected candidate ran once with the same pinned firmware and board.

At the guarded read the peer reported `PayloadReady`, chip select known and LOW, one completed header, position two and no payload bytes consumed. The guest received bit 21 HIGH. Its GPIO observation count advanced from 62 to 63 while the peer state and counters remained the same across the load.

The original subsequently received four bytes and committed GPIO149 HIGH. The native peer completed one header, payload and frame with no aborts. The audit verifies the original RX descriptor's length, direction and guest SRAM destination, and the SHA-256 of the response bytes. The first subsequent strict stop was a 32-bit GPIO117 read at `0x40010410`, PC `0x54a408`, at 11.6512 virtual seconds. No CPU fault or competing guard was recorded. The stock first frame matched the reference at 20.703627 virtual seconds. Faceclaw did not reach its first frame.

## Reproduction and audit

Use the pinned original local firmware and the previous private captures. The output directory is new, private, and outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_payload.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$hci_header_capture" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota" --output "$new_private_output"

python3 -B tools/compare_original_boot_hci_payload.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$hci_header_capture" \
  --output "$new_private_output" --audit

BLACKWALL_RENODE_HCI_PAYLOAD_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_hci_payload_boot_contract.py'
```
