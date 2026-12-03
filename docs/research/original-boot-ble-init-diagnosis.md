# Original BLE initialization return

The opt-in observation extends the pinned original Faceclaw boot beyond
the driver return and its first force-DFU decision. The original
enclosing BLE initialization may return to `0x4cc678`, select an update at
`0x4c9732`, or reach an existing unsupported access, fault, or watchdog
first. Both selected PCs halt before executing the instruction there.
The candidate inherits the earlier synthetic version, font, GPIO/reset,
and IOM6 assumptions. It receives no new device data, IRQ input or
host wire input. The default model, board, and watchdog are unchanged.

The source passes `firmware/ble_em9305.bin` to its existing file-open
routine. The audit distinguishes the open return, header inspection
and the original file check result. A zero open return reports only
that the original call returned zero. It does not establish whether
the file existed, whether the filesystem would have served it, or why
the call returned zero. An update-entry halt reports the guest's
decision before an update executes.

A complete return additionally requires the original receive ring
descriptor length, stride, buffer and initial indices, GPIO117 callback
registration and model enable, original NVIC IRQ59 priority and enable
stores, and the caller's original return. The NVIC evidence observes
original store operands and subsequent retirement. It does not establish
interrupt delivery. The original driver and version captures retain
independent exact-halt audits. In this extension, their earlier
observations are same-run checkpoints and do not claim an earlier halt.

Run the independent audit locally with the saved private directories.

```sh
python3 tools/compare_original_boot_ble_init.py --audit \
  --reference "$DRIVER_RETURN_CAPTURE" \
  --version-reference "$VERSION_REPLY_CAPTURE" \
  --output "$BLE_INIT_CAPTURE"
```

## Retained native result

The single candidate reached `0x4cc678` at instruction 116771437.
The halt hook observed 11.677143700 virtual seconds and the synchronized
machine snapshot recorded 12.009400000 virtual seconds. No guard, CPU
fault, or dropped observation competed with the halt. The stock first
frame re-audited at 20.703627 virtual seconds with its original frame hash.

The original file-open call returned zero, the header-inspection
routine was not observed, and the enclosing file check returned zero.
The candidate continued to initialize the eight-slot ring and enable
GPIO117 and NVIC IRQ59. The capture records the GPIO callback return
operand and the original NVIC priority and enable store operands.
The candidate did not reach the update entry.

The first offline audit expected the callback in the wrong SRAM slot.
The original instruction shifts R4, which retains the GPIO bank, and
overwrites R5. The corrected audit uses raw terminal SRAM at the slot
computed from R4 and compares the value to the callback return operand
from the same execution. The earlier observer's alternate slot value
does not establish callback registration. No second native run was
needed for the audit correction.
