# Original boot with the Faceclaw GPIO27 startup read

This opt-in diagnostic extends the [matched GPIO156 comparison](original-boot-gpio156-comparison.md) and the [invalid-font-header diagnosis](original-boot-xip-diagnosis.md). It uses the original stock bootloader in both lanes and independently verifies the earlier stock frame and Faceclaw stops. The stock lane's generated files and both board definitions match the previous XIP comparison.

The Faceclaw runtime samples the existing virtual GPIO27 source once during the original startup caller. The pinned original images confirm the HAL instruction window and both caller instructions. The candidate model checks original boot and XIP progression, Cortex-M context and VTOR, the exact HAL PC and wrapper LR, pin 27, the RD0 word address and bank, the aligned SRAM output pointer and saved startup LR, PAD27 configuration, and the original budget. The read requires the idle source to be HIGH before any falling edge. It uses one of the existing two runtime reads and sets no IRQ, edge, guest register or guest memory. The original HAL stores the bit, returns success, and the startup path skips the service call that would query a touch event. The physical input's behavior remains unverified.

## Observation

Stock reproduced the prior first complete 576 × 288 frame at 20.703627 virtual seconds with the same frame hash. Both lanes executed the five matched GPIO156 reads. The preceding Faceclaw comparison had stopped after 11.6284 virtual seconds at PC `0x48a7a4`, on the original first 32-bit GPIO27 read at `0x40010404`.

In this run Faceclaw again received two synthetic invalid font header values, cleared both descriptors, and reached the original font manager epilogue. The startup GPIO27 read returned `0x08000000` through the existing runtime source. The original HAL and wrapper returned success and the startup branch reached `0x52f116` with HIGH. One touch read was used and zero falling edges occurred. No host touch or UART peer response ran before the next stop.

At 11.6315 virtual seconds, Faceclaw stopped at PC `0x57ab2a` on IOM6 CQFLAGS `0x40056234`, with the single strict guard `cq-external-flags-unknown` and clear CPU fault registers. This is the same IOM6 boundary documented for the [older original-main startup flow](../hardware/power/iom6-startup-flow.md). The diagnostic supplied no CQFLAGS response. Faceclaw first-frame output and usable external font assets remain unverified.

## Reproduction and audit

Use the pinned Renode image and local firmware, the retained matched GPIO156 and XIP comparison captures, and a new private output directory outside the repository. Captures can contain firmware, SRAM and native logs.

```sh
umask 077
python3 -B tools/compare_original_boot_gpio27.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota" --output "$new_private_output"

python3 -B tools/compare_original_boot_gpio27.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --output "$new_private_output" --audit
```

The offline audit checks the original boot lineage, pinned firmware, derived scripts, GPIO and XIP evidence, and the stock frame against retained raw outputs. It distinguishes the modeled guard from CPU faults and ambiguous stops. The synthetic Renode test exercises the real bus and generated candidate model. It covers the default block, wrong context, caller, width and PAD, repeated sample rejection, and preservation of the existing runtime falling-edge sample and total read budget.

```sh
BLACKWALL_GPIO27_MATCHED_CAPTURE="$matched_gpio_capture" \
BLACKWALL_GPIO27_XIP_CAPTURE="$xip_diagnosis_capture" \
BLACKWALL_GPIO27_TEST_CAPTURE="$new_private_output" \
python3 -B -m unittest discover -s tests -p 'test_original_boot_gpio27.py'

BLACKWALL_RENODE_GPIO27_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_gpio27_startup_contract.py'
```
