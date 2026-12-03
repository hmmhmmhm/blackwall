# Original Faceclaw boot HCI write confirmation

This opt-in experiment follows the [write-ready comparison](original-boot-hci-write-ready-diagnosis.md).
The generated Faceclaw board retargets the write-confirmation reader from
the stock PC `0x501684` to `0x549fdc`. The stock lane retains its existing
inputs. Preflight validates both pinned code windows and the Thumb
boundaries of the load, its immediate successor, the conditional branch
and the HIGH target.

One confirmation read delegates to the existing GPIO and EM9305 models.
It requires the prior original HIGH witness, its single sample increment,
the still-committed LOW CS and the same live `WriteHeaderReady` state. The
diagnostic also checks CPU context, original command length and hash,
qualified reset, GPIO configuration and the absence of pending events or
write traffic at confirmation. Failed reads fall through to the existing
strict guard. The adapter supplies no command, reply or device state.

## Observation

The new stock lane reproduced the retained first frame and its 20.703627
virtual-second timestamp. In Faceclaw, the original confirmation load
returned `0x00200000`. The sample count advanced from 65 to 66. The original
HIGH branch executed at `0x549fea` and firmware proceeded through the existing
SPI model. The model recorded one accepted command. A later committed CS
release left the peer in `ReplyQueued`.

The first subsequent strict guard was the 32-bit GPIO117 reply-ready read at
`0x54a6a0` and address `0x40010410`, at 11.6530 virtual seconds. The run had no
CPU fault, competing guard or dropped event. The reply-ready guard remains
in place. The candidate did not reach a first frame.

The scoped offline audit confirms three ordered original IOM6 retention
call/return pairs, three exact-site read and post-store hits, three model
acceptances, and the retained word in stopped SRAM. The pinned one-per-disable
policy implies three eligible epochs. The exact ordinal and individual read
result of each of the two later epochs were unobserved. The retained idle and
write-ready audits continue to require their prior counts.

The path uses the earlier invalid XIP font-magic diagnosis, virtual GPIO/reset
state and synthetic IOM6 retention and EM9305 peer inputs. Original command
bytes and synthetic controller response bytes stay in private evidence.
Physical controller behavior, timing and trim data remain unverified.

## Reproduction and audit

Use the pinned local inputs and a new private output directory outside the
repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_write_confirm.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --write-ready-reference "$write_ready_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"
```

Replace the three firmware arguments with `--audit` to check a saved capture
and reference chain without starting a guest.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_WRITE_CONFIRM_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_write_confirm_boot_contract.py'
```
