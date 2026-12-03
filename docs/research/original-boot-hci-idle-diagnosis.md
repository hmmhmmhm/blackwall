# Original boot and the Faceclaw HCI idle GPIO read

This diagnostic continues the [payload-ready comparison](original-boot-hci-payload-diagnosis.md) with the same pinned original bootloader and original stock and Faceclaw mains. The stock lane retains the previous generated inputs. The candidate board switches only the existing idle reader PC from `0x501ab0` to `0x54a408`. Both images' pinned 16-byte windows contain the original GPIO word load, bit-21 extraction and LOW branch.

The Faceclaw adapter requires the original Cortex-M context, caller and pad, the qualified virtual reset, previous boot and payload lineage, and the original's committed CS release. The live peer must be `Consumed`, CS known and HIGH, readiness LOW, with one header, payload and frame, four consumed bytes and no abort. The adapter checks that no runtime event or the covered IRQ is pending, that the SPI FIFO is quiescent, and that the original RX descriptor and private response hash agree. It then delegates one word read to the existing model. The result is observed at the original load and branch. Failed conditions fall through to the existing strict guard.

The response used for the RX hash is the existing synthetic virtual peer event. No peer flags, pending events, input levels or firmware state are injected. Physical CS/RDY signaling, controller response and timing remain unverified.

## Observation

The refreshed stock lane reproduced the reference frame and its 20.703627-second virtual timestamp. At the Faceclaw idle read, the original GPIO149 release had committed, the peer reported `Consumed` with known HIGH CS, the descriptor and payload hash matched and the model reported no pending IRQ or runtime event. The original read returned LOW and entered its actual LOW branch. The sample counter rose from 63 to 64 without a peer state or counter change across the read.

The next strict stop was one 32-bit read of GPIO117 at `0x40010410` from Faceclaw PC `0x549fce`, the original write-ready consumer. It occurred at 11.6519 virtual seconds. There were no CPU faults, memory or system-control violations, competing guards, or dropped events. The candidate did not reach a first frame.

The live audit initially rejected the candidate because the original cleanup performed a second eligible IOM6 retention read after the LOW branch. That initial result and the native capture are preserved. The scoped offline audit confirms two ordered original call/return pairs, two exact-context read and post-store observations, the model's two accepted reads and one-per-disable policy, and the final raw retained word. Two distinct eligible disable epochs follow from the pinned model's enforcement. The second epoch's precise number and its separate read value were not captured. Prior comparison audits continue to require one read. The audit correction was applied offline without rerunning firmware.

## Reproduction and audit

Use the pinned local firmware, Renode image and previously retained private references. Use a new private output directory outside the repository.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_idle.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"

python3 -B tools/compare_original_boot_hci_idle.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --header-reference "$header_capture" \
  --payload-reference "$payload_capture" --output "$new_private_output" --audit

BLACKWALL_RENODE_HCI_IDLE_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_hci_idle_boot_contract.py'
```
