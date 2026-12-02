# Original stock bootloader candidate diagnostic

The diagnostic compares stock 2.4 main with one pinned Faceclaw 38 main. Both lanes use the original stock 2.4 bootloader, the canonical stock 2.4 board and peripheral model, and the same one-shot initial virtual-time deadline of 20.0875 seconds. The Faceclaw package supplies only the main image. The initial SRAM and ITCM use the canonical synthetic fills.

Run from the source checkout with the pinned Renode image already available in Docker. Supply local files you have permission to use. The command writes a new private directory and launches the candidate only after the stock control finishes with a guest-memory-verified first screen.

```sh
python3 -B tools/compare_original_boot_candidate.py \
  --boot "$original_stock24_boot" \
  --stock-main "$original_stock24_main" \
  --package "$faceclaw38_evenota" \
  --output "$new_private_directory"
```

The original bootloader starts at its own reset vector. The stock scenario schedules the existing virtual touch and UART exchange only if its readiness checks pass, so a lane stopped earlier receives no input. The tool retains each lane's actual boot/reset observations, guards, frame evidence and process log. It verifies the guest boot and main bytes against their original pins before execution and at the observed stop. A host observer records a machine abort without resuming execution.

```sh
python3 -B tools/compare_original_boot_candidate.py \
  --audit --output "$new_private_directory"
```

A modeled boundary is a limitation of this configuration at the observed point. The stock peripheral model contains firmware-specific PC checks, so a candidate can take an original handoff and then hit a model boundary on an otherwise familiar peripheral. Both lanes must show the same original boot reset. The audit records whether each lane observed handoff. A stop without handoff leaves the bootloader decision unknown. A first-frame result requires a complete, nonuniform frame verified against guest SRAM and the original virtual input sequence. The result applies to the modeled run and its scripted virtual inputs.

## Observed comparison

The stock control reached the 20.0875-second input deadline, completed the modeled touch/UART sequence and captured its first complete screen at 20.703627 virtual seconds. The 576 × 288 frame matched the retained guest SRAM.

The Faceclaw 38 lane observed the same original boot reset and handoff contexts, then observed the candidate main reset at `0x601a3e`. At 10.8892 virtual seconds the unchanged stock guard stopped a 32-bit read at `0x40010414` from candidate PC `0x48a7a4`. The stock GPIO156 fixture authorizes that register read at stock PC `0x49668c`. The candidate stopped before the common input deadline with no touch, UART replies or screen capture. This establishes the modeled GPIO boundary after successful bootloader handoff. Whether the candidate can progress to a first screen with an independently reviewed peripheral model remains open.

The first attempt retained a host log with an early machine abort. Its synchronous virtual interval did not return to the initial observer, so it could not establish the first boundary. The one-shot timer and host abort polling reproduced the stock timing and captured the candidate's stopped state in a fresh pair. The offline audit rechecked both lanes, and isolated missing-file and swapped-image controls were rejected.

Run the regression checks against a retained private capture. Mutations run in temporary copies.

```sh
BLACKWALL_CANDIDATE_TEST_CAPTURE="$private_capture"   python3 -B -m unittest discover -s tests -p test_original_boot_candidate_comparison.py
```
