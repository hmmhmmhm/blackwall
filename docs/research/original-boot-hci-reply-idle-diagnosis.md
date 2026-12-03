# Original Faceclaw boot idle after the first HCI reply

This opt-in experiment continues the [reply-payload comparison](original-boot-hci-reply-payload-diagnosis.md).
It keeps the initial idle gate and uses a distinct one-read gate at
the same original Faceclaw GPIO load `0x54a408`. Preflight verifies the
pinned load, bit extraction and LOW branch destination. The reply wrapper's
saved caller, 15-byte receive descriptor, actual guest response digest,
completed reply and eighth committed CS output identify the reply use of
this load.

The adapter delegates to the existing controller when the peer is
`Consumed` with known HIGH CS, LOW readiness, one completed command reply,
and no pending event or interrupt. The digest must match the original
receive-return witness. The receive-return PC is shared between the initial
event and the command reply. Both visits must occur in order. CS and
receive observations may share a virtual tick, so their retired-instruction
ordering identifies the original release before the GPIO load. The stock
inputs and other guards retain their existing behavior.

## Observation

The fresh stock lane reproduced the retained first frame at 20.703627
virtual seconds. The initial candidate attempt stayed at the original
reply-idle guard. Its admission condition had counted the shared
receive-return PC only once. The captured execution showed the initial
event and command reply separately reaching that PC. The corrected
candidate used the same firmware and model and changed only the
expected count of the shared observer. The first capture remains intact.

On the corrected run, the original GPIO load returned LOW, the sample
count rose from 69 to 70, and the guest took the original LOW branch.
The live peer remained `Consumed` with known HIGH CS and one completed
reply. The first subsequent strict guard was a **second** original
32-bit write-ready read of GPIO117, address `0x40010410` at PC `0x549fce`,
at 11.6540 virtual seconds. Its stack and command pointer differ from
the first write. No CPU fault, competing guard or dropped event
appeared. The candidate did not reach a first frame.

After the LOW branch, the original guest made a fourth IOM6 retention
call. This run's native sequence, read and post-store hits, model
acceptances, and final retained SRAM word agree. Four eligible epochs
follow from the pinned model's one-read-per-disable policy. The exact
ordinal and individual sample of each later epoch are unobserved.
Retained comparison audits preserve their original count requirements.

The guest reused the earlier command and reply SRAM by the final stop.
The current run's passive receive-return and idle observations record
matching digests in both its native log and exports. The terminal SRAM
does not preserve the earlier bytes at those locations. Earlier retained
raw bytes establish the expected command and synthetic response, and
the current run's live observations establish the comparisons at their
respective times.

The cumulative experiment uses the invalid XIP font input, modeled GPIO
and reset behavior, synthetic IOM6 retention and a synthetic EM9305
peer. Physical controller behavior, trim data and real signal timing
remain unverified.

## Reproduction and audit

Use pinned local inputs and a new private directory outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_reply_idle.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --write-ready-reference "$write_ready_capture" --write-confirm-reference "$write_confirm_capture" \
  --reply-ready-reference "$reply_ready_capture" --reply-payload-reference "$reply_payload_capture" \
  --output "$new_private_output" --boot "$original_stock24_boot" \
  --stock-main "$original_stock24_main" --package "$faceclaw38_evenota"
```

Replace the three firmware arguments with `--audit` to verify retained
evidence without starting a guest.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_REPLY_IDLE_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_reply_idle_boot_contract.py'
```
