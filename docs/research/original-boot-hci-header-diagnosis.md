# Original boot and the Faceclaw HCI header GPIO check

This diagnostic continues the [GPIO117 reset comparison](original-boot-gpio117-reset-diagnosis.md). It keeps the pinned original bootloader, the exact stock and Faceclaw mains, and the existing virtual input conditions. The stock lane has the previous board and runtime. The generated Faceclaw board changes only the existing EM9305 model's SPI header reader from stock `0x50190c` to Faceclaw `0x54a264`. Other HCI PCs and peer settings remain as declared by the stock board.

Both original mains read GPIO117's 32-bit word at `0x40010410` through R8 and test bit 21. The diagnostic checks their matching original instruction windows. On the Faceclaw read, a passive observer records CPU and raw virtual time, PAD117, reset state and times, the peer's state and readiness, and counters. A GPIO output observer records committed pin149 writes through the existing output-latch event. It supplies no GPIO level, does not call the read method or synchronize virtual time, and does not drive the pin.

The existing model may report readiness unknown. In particular, a queued virtual peer with unknown chip select reports `-1`. In that case the guest read still reaches the strict guard and no word is supplied. In the generated-board Renode unit test, a configured and committed synthetic GPIO149 write allowed the queued peer to report ready. The sample consumed a GPIO observation but did not advance the peer's SPI header or payload state. This is a model test, and physical EM9305 CS/RDY pin state or timing remains unverified. The earlier invalid-font and IOM6 retention responses remain synthetic.

## First capture and observer correction

The first fresh stock lane reproduced the prior frame. The first Faceclaw capture recorded the actual header GPIO load returning `0x00200000` and stopped at the next GPIO117 check. The full audit rejected the capture because IronPython could not serialize the observer's boxed CLR numeric values, so its peer and chip-select evidence was missing. The first candidate capture remains unchanged. The repeat used the same generated hardware model, board, firmware and memory settings with explicit JSON primitive conversion in the observer export. The original successful stock lane was audited again and reused.

## Audited observation

The corrected Faceclaw run observed a committed GPIO149 HIGH at 11.6312 virtual seconds, before the original header GPIO read at 11.6509319 seconds. The observer saw PAD117 `0x93`, a qualified reset release, chip select known and high, peer state `Queued` and model readiness 1. The original load returned `0x00200000`. The GPIO sample count increased from 61 to 62. Peer state, header/payload/frame counts and position remained unchanged across the read.

A later committed GPIO149 LOW was observed at 11.6510 seconds. The first subsequent strict stop was a 32-bit GPIO read at `0x40010410`, PC `0x54a388`, at 11.6512 virtual seconds. The existing board's payload readiness PC was retained. The stop recorded a single guard, clear CPU fault registers, no memory or system-control violations, and no dropped observations. The stock frame hash and 20.703627-second time matched its retained comparison. No candidate frame was observed.

## Reproduction and audit

Use the pinned Renode image and the retained private comparison captures. The output is a new private directory outside the repository and can contain original firmware and guest SRAM.

```sh
umask 077
python3 -B tools/compare_original_boot_hci_header.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --output "$new_private_output" \
  --boot "$original_stock24_boot" --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota"

python3 -B tools/compare_original_boot_hci_header.py \
  --reference "$matched_gpio_capture" --xip-reference "$xip_diagnosis_capture" \
  --gpio27-reference "$gpio27_startup_capture" --iom6-reference "$iom6_capture" \
  --gpio117-reference "$gpio117_capture" --output "$new_private_output" --audit

BLACKWALL_RENODE_HCI_HEADER_UNIT=1 \
python3 -B -m unittest discover -s tests -p 'test_renode_hci_header_boot_contract.py'
```
