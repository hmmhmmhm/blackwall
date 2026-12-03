# Original boot with the Faceclaw GPIO117 reset handshake

This opt-in diagnostic continues the [IOM6 retention comparison](original-boot-iom6-retention-diagnosis.md) with the same original stock bootloader and exact stock and Faceclaw mains. The stock lane keeps the earlier board and runtime. The generated Faceclaw board changes only the existing reset fixture's fall and rise reader PCs, from `0x501bf2` and `0x501c1a` to `0x54a54a` and `0x54a572`. The later SPI and HCI consumer PCs stay at their previous settings. The diagnostic checks the original main pins and both matching 14-byte instruction windows.

The original guest drives GPIO93 low and high and then waits for GPIO117 low and high. The existing [EM9305 reset hypothesis](../hardware/communication/em9305-reset-hypothesis.md) requires the original configured reset writes and a minimum 1 µs virtual assertion. After release, it presents a high-impedance sample as HIGH only with the original pull-up configuration during the first 10 µs. The model presents LOW from 10 to 999 µs and HIGH at 1000 µs. These thresholds are explicit virtual assumptions, and the physical chip and pin timing remain unmeasured. The host does not set GPIO93 or GPIO117, send an IRQ, or write guest state. The earlier GPIO156 and GPIO27 inputs, synthetic invalid XIP font headers, and synthetic representative IOM6 retention value remain part of this diagnostic.

The observer records the actual GPIO93 assert and release timestamps and the first sample at each modeled phase. It uses the original polling branches without using a single LR for the entire loop, because the original delay calls change LR. The existing model decides read acceptance. The observation does not replace its address, PC, CPU, pin register, pad configuration or reset gates.

## Observation

Stock reproduced its previous frame hash at 20.703627 virtual seconds. The first Faceclaw capture observed the full reset handshake but failed the offline audit because its immediate abort and later machine records differed by 68,200 ns despite the same stop PC and no wire input. That capture is preserved. The candidate alone was rerun with an observation change that records both clocks and compares the full CPU register set, VTOR, and instruction counter. The audit accepts equal clocks or the exact next observed 100 µs synchronization boundary only when architecture is identical. It rejects the same PC with a changed register, instruction count or VTOR. Stock's audited capture was reused, and the candidate board, firmware, and model were byte-identical across both candidate runs.

The corrected candidate asserted GPIO93 at 11,631,261 virtual µs and released it at 11,649,919 µs. The original fall wait observed HIGH after 1 µs and LOW after 17 µs. The original rise wait observed HIGH after 1005 µs. It used 2 fall and 59 rise reads and left both wait loops. The two clock witnesses agreed at 11.651 seconds on this run, and the instruction count and CPU state matched. No events were dropped.

The single next strict stop was a 32-bit read from GPIO117 at PC `0x54a264` with R8=`0x40010410`. This is the original SPI header precheck, outside the two retargeted reset-reader PCs. The CPU fault registers were clear. No host touch or UART replies ran, and Faceclaw did not produce a first frame.

## Reproduction and audit

Use the pinned local firmware and Renode image, the earlier private captures, and a new private directory outside the repository. Outputs can contain native logs, original firmware, and guest SRAM.

```sh
umask 077
python3 -B tools/compare_original_boot_gpio117.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota" --output "$new_private_output"

python3 -B tools/compare_original_boot_gpio117.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --output "$new_private_output" --audit
```

The offline audit checks generated inputs, byte windows, original boot lineage, previous modeled stop, stock frame, model timestamps, and original branch evidence. The synthetic Renode test checks the existing bus and virtual model for unreleased or short reset, bad PC, R6, PAD or width, repeated samples at the same time, and phase boundaries.

```sh
BLACKWALL_GPIO117_MATCHED_CAPTURE="$matched_gpio_capture" \
BLACKWALL_GPIO117_XIP_CAPTURE="$xip_diagnosis_capture" \
BLACKWALL_GPIO117_GPIO27_CAPTURE="$gpio27_startup_capture" \
BLACKWALL_GPIO117_IOM6_CAPTURE="$iom6_capture" \
BLACKWALL_GPIO117_TEST_CAPTURE="$new_private_output" \
python3 -B -m unittest discover -s tests -p 'test_original_boot_gpio117.py'

BLACKWALL_RENODE_GPIO117_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_gpio117_reset_contract.py'
```
