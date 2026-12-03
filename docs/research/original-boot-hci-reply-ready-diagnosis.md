# Original Faceclaw boot HCI reply readiness

The opt-in experiment follows the [write-confirmation comparison](original-boot-hci-write-confirm-diagnosis.md).
It changes the generated Faceclaw reply-wait PC from the stock `0x501d48`
to `0x54a6a0`. Preflight checks the original instruction window and Thumb
instruction boundaries through the taken HIGH branch. The stock lane and
other modeled read sites retain their existing inputs.

The adapter requires the original saved caller, command and receive
descriptor pointers, qualified reset, and a known HIGH CS after six ordered
original GPIO149 output commits. The fifth commit is a second LOW write, so
both LOW writes must appear in the capture. The live peer must be in
`ReplyQueued` with one accepted command, no consumed reply, no pending IRQ
or runtime event, and a quiescent SPI FIFO. One word read delegates to the
existing model and preserves the peer state. Rejected requests reach the
existing strict guard.

The experiment compares the accepted guest command with stopped SRAM and a
digest of the existing peer's actual TX history. It observes the next
original header request and its receive bytes in stopped guest SRAM. The
capture does not reconstruct a write-capacity response from the configured
model capacity. Private command and response bytes are not included here.

## Observation

The new stock lane reproduced its retained first frame at 20.703627 virtual
seconds. The candidate's original reply-ready load returned `0x00200000`,
advanced the GPIO sample count from 66 to 67, and took the HIGH branch at
`0x54a6b4`. The original firmware accepted the following header-ready
sample, committed LOW CS and completed a second read header. The stopped
SRAM and the guest length register show that the header offered 15 reply
bytes. The peer reached `ReplyPayloadReady` with three completed headers,
two completed payloads and two completed frames. The reply payload was
not read.

The next sole strict guard was the 32-bit GPIO117 reply-payload-ready read
at PC `0x54a388`, address `0x40010410`, at 11.6532 virtual seconds. The
candidate reached no first frame and recorded no CPU fault, competing guard
or dropped event. The scoped audit counts the later header only after it
checks these original events, CS commits and stopped SRAM. Retained baseline
audits still require their original header and payload counts.

The prior invalid XIP font-magic input, virtual startup GPIO and reset state,
IOM6 retention representative and synthetic EM9305 peer are part of this
run. Physical controller responses and signal timing remain unverified.

## Reproduction and audit

Use pinned local firmware and a new private output directory outside the
repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_reply_ready.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --write-ready-reference "$write_ready_capture" --write-confirm-reference "$write_confirm_capture" \
  --output "$new_private_output" --boot "$original_stock24_boot" \
  --stock-main "$original_stock24_main" --package "$faceclaw38_evenota"
```

For an offline audit, replace the three firmware arguments with `--audit`.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_REPLY_READY_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_reply_ready_boot_contract.py'
```
