# Original Faceclaw boot version-command write confirmation

The optional diagnostic follows the [version write-ready comparison](original-boot-hci-version-write-ready-diagnosis.md).
It permits a distinct, single confirmation read at the shared original
Faceclaw GPIO instruction `0x549fdc`. The stock profile and the existing
first-command gate keep their prior inputs and behavior. Preflight verifies
the pinned Thumb load, immediate post-load observation, branch and HIGH
target. The generated candidate reuses the shared observer locations.

The version confirmation requires the earlier admitted version HIGH, its
sample number, the original saved caller chain and command SHA-256, the
original PAD and CPU context, and the ninth original CS commit. The live
peer must remain in `WriteHeaderReady` with known LOW CS and a quiescent FIFO.
One read delegates to the existing model. The diagnostic supplies no new
data or peer state.

## Observation

The previously fresh stock capture was re-audited at its unchanged
20.703627 virtual-second first-frame timestamp. The fresh candidate's
confirmation returned `0x00200000` and advanced the GPIO sample count
from 71 to 72. The original HIGH branch at `0x549fea` then led through
the existing SPI model. The model recorded two accepted commands and
the second reply became queued. The candidate stopped at one 32-bit
GPIO117 read of `0x40010410` at the distinct version reply-ready context,
PC `0x54a6a0`, at 11.6550 virtual seconds. No competing guard, CPU fault
or dropped event appeared. The candidate did not reach a first frame.

The original guest executed a fifth IOM6 retention call after the second
confirmation. The scoped audit checks the ordered calls and returns,
five read and store observations, five model acceptances and the retained
word in stopped SRAM. The one-read-per-disable model implies five
eligible epochs. The exact ordinal and individual sample of the later
epochs remain unobserved. Retained comparison audits keep their earlier
count requirements.

The original version command remains in stopped SRAM and its digest agrees
with both current-run read witnesses. The guest reused the inner write
frame by the final stop, and the header request and immediate saved caller
are recorded in the same-run native snapshots. The outer saved callers
remain available in stopped SRAM. The accepted-command counter and CS
release establish that the existing modeled transport completed the write.
This run has no complete raw SPI transcript of the second transfer and
does not read the queued reply.

The cumulative path depends on invalid XIP font magic, modeled GPIO and
reset behavior, a synthetic IOM6 retention representative and virtual
EM9305 inputs. Physical behavior, timing and trim data remain unverified.
Private command and response bytes stay in the capture.

## Reproduction and audit

Use the pinned firmware and private references. Choose a new private
output directory outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_version_write_confirm.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --idle-reference "$idle_capture" \
  --write-ready-reference "$write_ready_capture" --write-confirm-reference "$write_confirm_capture" \
  --reply-ready-reference "$reply_ready_capture" --reply-payload-reference "$reply_payload_capture" \
  --reply-idle-reference "$reply_idle_capture" --version-write-ready-reference "$version_write_ready_capture" \
  --output "$new_private_output" --boot "$original_stock24_boot" \
  --stock-main "$original_stock24_main" --package "$faceclaw38_evenota"
```

Replace the three firmware arguments with `--audit` to verify saved evidence
without starting a guest.

```sh
python3 -B -m unittest discover -s tests -p 'test_original_boot*.py'
BLACKWALL_RENODE_HCI_VERSION_WRITE_CONFIRM_UNIT=1 \
  python3 -B -m unittest discover -s tests -p 'test_renode_hci_version_write_confirm_boot_contract.py'
```
