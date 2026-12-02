# Original boot with the Faceclaw missing-font diagnosis

This opt-in comparison uses the original stock bootloader and the matched GPIO156 LOW/budget-five fixture in both lanes. The stock lane uses the same scripts and board as the [matched GPIO156 comparison](original-boot-gpio156-comparison.md). The Faceclaw 38 lane changes only the two read PCs in the generated board's existing `missing-font-magic-only` block. The generated runtime adds passive instruction observations and SRAM reads. Both lanes require the pinned original firmware, stock model, and Renode image.

The existing MSPI1 model returns the diagnostic value `0xffffffff` at the two specified 32-bit loads. It checks Cortex-M bus context, enabled XIP, power and clock readiness, exact offset/PC/base register and first-to-second ordering. It supplies each header once. Every other access remains subject to the existing strict guard. The [font contract](../hardware/display-gpu/xip-font-resource-contract.md) describes the original magic check and descriptor-clearing branches. This synthetic response exercises those original error branches. Actual external font bytes and physical behavior remain unknown.

## Observation

The reference capture was independently audited from native logs, original guest bytes, and raw frame data. Its stock lane displayed a first complete 576 × 288 frame at 20.703627 virtual seconds. Its Faceclaw lane stopped at PC `0x47132c` on its first 32-bit read at `0x80100000`, at 11.3172 virtual seconds.

Each new lane ran once. Stock matched the reference frame hash and time. Faceclaw observed the same five accepted GPIO156 LOW samples and then both XIP loads, at `0x80100000` and `0x80700000`. Both original error branches received `0xffffffff`. SRAM reads taken after their original stores showed zero in both descriptor words. The first capture's passive manager observer used `0x4715b2`. The reviewed epilogue is `0x4715f2`, so the capture provides no direct epilogue observation. The offline auditor verifies the first capture's actual script. New captures use the reviewed address.

Faceclaw then stopped at 11.6284 virtual seconds on a 32-bit GPIO read at `0x40010404` (PC `0x48a7a4`, R0=27, LR=`0x5574d1`). This was the only recorded guard hit. The CPU fault registers were clear. The initial deadline had yet to fire, and the runtime recorded no touch injection or UART replies. The existing RD0 touch model uses a PC check configured for the stock reader at `0x49668c`. Faceclaw first-screen output and physical pin behavior remain unverified.

## Reproduction and audit

Use the pinned local firmware and Renode image, an existing matched GPIO156 reference capture, and a new private output path outside Git. The selected output directory can contain original images, guest RAM and logs.

```sh
umask 077
python3 -B tools/compare_original_boot_xip.py \
  --reference "$matched_gpio_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"

python3 -B tools/compare_original_boot_xip.py \
  --reference "$matched_gpio_capture" --output "$new_private_output" --audit
```

The offline audit checks both lanes' initial and stopped guest image exports, boot lineage, matched GPIO evidence and derived script bytes. It checks the two original error branches against the device model's read count and the descriptor snapshots. A guard plus a CPU fault, multiple guards, or repeated guard accesses is classified as ambiguous. The native logs and raw outputs remain available if the diagnostic exits unsuccessfully.

```sh
BLACKWALL_XIP_REFERENCE_CAPTURE="$matched_gpio_capture" \
BLACKWALL_XIP_TEST_CAPTURE="$new_private_output" \
python3 -B -m unittest discover -s tests -p 'test_original_boot_xip.py'

BLACKWALL_RENODE_XIP_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_boot_xip_contract.py'
```
