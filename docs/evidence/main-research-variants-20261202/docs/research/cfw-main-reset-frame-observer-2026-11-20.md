# Direct-main reset and frame observations

Three pinned virtual frame scenarios—Faceclaw 38, Faceclaw 39, and Glassly—were run from their respective main reset vectors. In each run an execution observer captured PC `0x601a3e`, SP `0x2007fb00`, and vector table `0x438000`, matching the supplied image vectors. Each scenario supplied virtual touch and UART responses and produced a 576 × 288 frame whose bytes matched the captured guest SRAM. The source main image remained unchanged; CPU, memory-policy, GPU and configured guard checks passed.

All three frame hashes were `5bed2a24ac17aa73a627552376d35af5c27988fd57e60e12faa7c29b55403501`; this establishes output equality for these fixed scenarios, not general firmware equivalence. Their [recorded evidence](../data/cfw-main-reset-frame-observer-2026-11-20.json) includes input, model, runtime and witness hashes. The reports and memory captures remain private, and reproducible input copies were removed after hashing.

Older direct-main frame captures that lack an entry observer remain usable as frame evidence but are not treated as a reset observation. These runs do not execute a bootloader or boot ROM, prove physical compatibility, or establish long-term stability. The fixed P06/P07 gates retain their other prerequisites and remain unverified.
