# Executed appended code in a virtual boot-to-frame run

A reference-layout Faceclaw 38 candidate was produced offline: replace the Thumb `NOP.W` at `0x601a6c` (`aff30080`) with `ddf1ecba` (`b.w 0x7df048`); append `00bf22f611bd` at `0x7df048` (`nop; b.w 0x601a70`). Both branch destinations were independently decoded using Capstone. This modifies only a private virtual input.

The reviewed stock 2.4 bootloader fixture ran with the candidate and experimental shared IOM. Observer sequence recorded boot reset, main reset, branch site `0x601a6c`, and appended address `0x7df048`, each once in that order. The scenario then produced a 576×288 guest frame, independently matched to the captured SRAM slice. [Hashes and exact observations](../data/appended-code-execution-frame-2026-11-20.json) are retained. The return address was not directly observed, so the frame does not prove the exact return sequence. Virtual touch and UART responses were supplied; no physical hardware was accessed.

The candidate is one checked reference-layout modification, not evidence of general firmware compatibility. This result supplies partial evidence for the changed-code scenario; the broader P06–P08 prerequisites and controls remain open.
