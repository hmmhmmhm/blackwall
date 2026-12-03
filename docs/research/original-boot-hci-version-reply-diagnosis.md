# Second original-boot HCI version reply

This opt-in comparison extends the pinned original Faceclaw boot from the second
version-command confirmation through the original version log. It reuses the
audited stock frame at 20.703627 virtual seconds. The stock scripts, both board
descriptions, and the default peripheral models retain their original bytes.

The candidate accepts four GPIO117 word reads in order. The reads are the
second reply wait, receive header, receive payload, and idle. The distinct
version caller, original command digest, prior write confirmation, original
receive descriptor, and committed chip selects qualify the reads. Each site
must also agree with the live peer phase and transport counters. The
existing peer provides the levels. A mismatch leaves the access with the
strict guard. The terminal hook stops the CPU at `0x549f08` after the
original logging call and before subsequent initialization.

The single bounded candidate run reached `0x549f08` at 11.748600 virtual seconds
and instruction 116555030. The capture links three HIGH samples and one LOW
sample to the original instructions. It contains the second response's
two-byte header, a completed 11-byte SPI body transfer, the receive descriptor
and bytes captured at its original return, the resulting four-byte
version word in terminal SRAM, and one matching UART version message.
The terminal CPU reported zero faults and no dropped observations.
The response came from the existing synthetic version scenario. The
earlier synthetic font failure and IOM6 retention assumptions still apply.
This evidence covers the pinned virtual transaction through its log.

The native run also completed a sixth original IOM6 retention function call
after the reply idle branch. An initial offline audit expected five and
failed. The scoped audit verifies six ordered original call and return
observations, six accepted reads and original read and store hits, the
unchanged one-read-per-disable budget with unknown global input, and the
final retained word in SRAM. Distinct eligible epochs follow from the pinned
model's invariant. The capture does not record their individual epoch
ordinals or each later returned value.

The original version-command stack slot is overwritten before the terminal.
This scope checks its contemporaneous native snapshot digests and the
runtime command gate. The independently re-audited predecessor still
requires its original raw terminal stack. Physical values, wire timing,
the original device's version, and behavior beyond the terminal are
unverified. The separate main-reset transport experiments are historical
cross-checks for the instruction path.

To audit saved captures locally, substitute the private capture directories.

```sh
python3 tools/compare_original_boot_hci_version_reply.py --audit \
  --reference "$VERSION_WRITE_CONFIRM_CAPTURE" \
  --receipt-reference "$INITIAL_REPLY_PAYLOAD_CAPTURE" \
  --output "$VERSION_REPLY_CAPTURE"
```

Without `--audit`, the command uses the same verified predecessors, creates
a fresh private output directory, and runs one candidate against the
retained stock baseline. Firmware, private response bytes, and captures
remain local.
