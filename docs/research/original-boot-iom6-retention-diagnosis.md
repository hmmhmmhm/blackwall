# Original boot with the Faceclaw IOM6 retention reader

This opt-in diagnostic continues the [GPIO27 startup comparison](original-boot-gpio27-startup-diagnosis.md) with the same original stock bootloader and original stock and Faceclaw mains. The stock lane retains the prior generated input files. The candidate board changes the existing IOM6 retention reader PC from `0x581e82` to `0x57ab2a`. Candidate observation code records the original call, read, store and return, and reads the model's state and guest SRAM. It does not inject CQ inputs or write guest state.

The existing [IOM6 retention model](../hardware/power/iom6-retention-copy-contract.md) checks power, SPI configuration, clock, DMA trigger, submodule, CQ configuration and indices, IRQ mask, SPI quiescence, CPU and handle context, and the retention epoch. The selected profile permits one response per genuine disable epoch and does not refill it on duplicate disable. Global external inputs remain unknown. The existing value `0x8c40` is a synthetic representative for the retention copy. It is not a reading from an actual peripheral. The earlier two invalid XIP font-header responses remain synthetic as well.

## First capture

Stock reproduced the prior first frame and its 20.703627-second virtual timestamp. The Faceclaw run reported one IOM6 retention response, retained `0x8c40` at guest SRAM `0x200401a4`, and reached the original caller return. Its first strict stop was a 32-bit GPIO read at `0x40010410`, PC `0x54a54a`, at 11.650 virtual seconds. The CPU fault registers were clear.

The first candidate capture failed the full lineage audit. The initial observations used the shared IOM reader and store addresses without filtering the controller and caller. Earlier accesses for another module filled the bounded event stream and displaced 187 records, including the original boot events. This capture remains separate from successful audits. The corrected observer qualifies the pinned Faceclaw IOM6 startup caller, module handle and VTOR before recording the before/after state. It leaves the guest and the hardware model gates unchanged.

The correction ran only the candidate again with the same firmware, memory fills, board, model and launch settings. The already audited stock frame was reused. The retry had zero dropped observations. At the original IOM6 load the controller was powered, SPI was quiescent, and the model was in disable epoch 1 with zero retention responses. After the original store the model had consumed epoch 1 exactly once, and R1 and guest SRAM `0x200401a4` both held `0x8c40`. The stopped raw SRAM independently contained the same word. The original caller returned, and the candidate again stopped at the GPIO117 read at the same time. No second guard, CPU fault, memory-policy violation, system-control violation, host touch or UART reply was observed. A Faceclaw frame was not reached.


## Reproduction and audit

Use the pinned local original firmware and Renode image, the three earlier captures, and a new private directory outside the repository for the outputs. The new capture can contain native logs, original firmware, and guest SRAM.

```sh
umask 077
python3 -B tools/compare_original_boot_iom6.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"

python3 -B tools/compare_original_boot_iom6.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --output "$new_private_output" --audit
```

The audit verifies pinned original images, both reader/caller windows, the baseline CQFLAGS guard and first frame, prior lineage, the generated files, and the model and RAM observations from the same run. It compares the original retention store to the stopped raw SRAM and classifies strict stops, CPU faults, and ambiguous stops separately. The Renode test drives the existing generated-board IOM6 model to verify access rejections and retained epoch behavior.

```sh
BLACKWALL_IOM6_MATCHED_CAPTURE="$matched_gpio_capture" \
BLACKWALL_IOM6_XIP_CAPTURE="$xip_diagnosis_capture" \
BLACKWALL_IOM6_GPIO27_CAPTURE="$gpio27_startup_capture" \
BLACKWALL_IOM6_TEST_CAPTURE="$new_private_output" \
python3 -B -m unittest discover -s tests -p 'test_original_boot_iom6.py'

BLACKWALL_RENODE_IOM6_BOOT_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_iom6_boot_retention_contract.py'
```
