# Original Faceclaw boot version-command write readiness

This opt-in experiment follows the [reply-idle comparison](original-boot-hci-reply-idle-diagnosis.md).
The original version request reaches the same Faceclaw GPIO reader as
the first command. The separate gate checks the saved original call
chain and a digest of the nine bytes actually present in the new guest
command buffer. Those bytes match the existing synthetic peer's version
read request. The gate also checks the prior reply-idle LOW, four
accepted IOM6 retention reads, and all nine original CS output commits.

One GPIO read delegates to the existing model when the live peer is in
`WriteHeaderReady` with known LOW CS, a quiescent SPI FIFO, and exactly one
completed command and reply. It requires the reviewed pad, CPU, ownership
and descriptors. The original stock files and other read gates retain
their existing behavior. The new gate supplies no command or response
bytes.

## Observation

An independent re-audit of the retained stock lane confirmed its
first-frame digest and 20.703627 virtual-second timestamp. Its generated
inputs are byte-identical under the new diagnostic. The fresh candidate
returned `0x00200000` at the original load `0x549fce`; the sample count
advanced from 70 to 71, and the original guest reached the HIGH path at
`0x549fd8`. The live peer remained `WriteHeaderReady` with known LOW CS
and unchanged protocol counts. The version request and saved caller words
were still present in stopped guest SRAM.

The next sole strict guard stopped the second 32-bit write confirmation
at PC `0x549fdc`, GPIO117 address `0x40010410`, at 11.6540 virtual seconds.
There were no competing guards, CPU faults or dropped events. The second
SPI transaction had not started and the candidate had not reached a
first frame.

This run includes the earlier invalid XIP font input, virtual GPIO and
reset state, synthetic IOM6 retention representative, and virtual HCI
event and response. The prior IOM6 ordinal and individual later samples
remain unobserved. Physical controller behavior, trim data and timing
remain unverified. The raw guest commands and response bytes stay in
the private evidence.

## Reproduction and audit

Use pinned local inputs and a new private directory outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_version_write_ready.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --write-ready-reference "$write_ready_capture" --write-confirm-reference "$write_confirm_capture" \
  --reply-ready-reference "$reply_ready_capture" --reply-payload-reference "$reply_payload_capture" \
  --reply-idle-reference "$reply_idle_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"
```

Replace the three firmware arguments with `--audit` to check saved evidence
without starting the emulator.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_VERSION_WRITE_READY_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_version_write_ready_boot_contract.py'
```
